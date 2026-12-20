"""Draft-only API and worker regressions. No compose services or user data."""

import socket
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from redis import ConnectionError as RedisConnectionError
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from kural import events, queue, worker
from kural.agents import pipeline
from kural.agents.research import graph as research
from kural.api import (
    routes_analytics,
    routes_assets,
    routes_calendar,
    routes_edits,
    routes_ideas,
    routes_jobs,
    routes_projects,
    routes_publish,
    routes_runs,
    routes_scripts,
)
from kural.config import get_settings
from kural.copilot.tools import dispatch
from kural.db import session as db
from kural.db.base import Base
from kural.db.models import (
    Asset,
    AssetVersion,
    Edit,
    Idea,
    Job,
    PostMetric,
    PostRow,
    Project,
    RenderRow,
    ReportRow,
    Run,
    ScriptRow,
    SourceRow,
)
from kural.publish import service as publishing
from kural.tools.fetch import FetchResult
from kural.tools.search import SearchResult


@compiles(JSONB, "sqlite")
@compiles(ARRAY, "sqlite")
def _json(*args, **kwargs):
    return "JSON"


BODY = {"title": "Topic", "source": {"kind": "topic", "value": "Topic"}, "formats": ["blog"]}
KEY = {"Idempotency-Key": "same-operation"}


@pytest.fixture
def studio(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    monkeypatch.setenv("AUTO_APPROVE", "true")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    engine = create_engine(f"sqlite:///{tmp_path}/isolated.sqlite")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "_engine", engine)
    monkeypatch.setattr(db, "_factory", sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(events, "_client", Mock())
    monkeypatch.setattr(worker, "checkpointer_for", lambda *_: nullcontext(InMemorySaver()))
    pool = AsyncMock()
    monkeypatch.setattr(queue, "_pool", pool)
    network = Mock(side_effect=AssertionError("unexpected network call"))
    monkeypatch.setattr(socket.socket, "connect", network)
    monkeypatch.setattr(publishing, "publisher_for", network)
    monkeypatch.setattr(worker.HttpRenderer, "render", network)
    monkeypatch.setattr(
        pipeline,
        "run_research",
        Mock(return_value={"report": {"summary": "Synthetic research."}, "sources": []}),
    )
    app = FastAPI()
    for module in (
        routes_projects, routes_runs, routes_ideas, routes_assets, routes_scripts, routes_calendar,
        routes_jobs, routes_edits, routes_publish, routes_analytics,
    ):
        app.include_router(module.router, prefix="/api")
    with db.session_scope() as session:
        session.add(Idea(id="idea", title="Topic"))
    try:
        yield TestClient(app), pool.enqueue_job
        network.assert_not_called()
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.mark.parametrize("url", ["/api/projects", "/api/ideas/idea/project"])
def test_idea_02_simultaneous_retries_and_read_only_reopen(studio, url):
    client, enqueue = studio
    barrier = Barrier(2)

    def create(_):
        barrier.wait(timeout=5)
        response = client.post(url, json={**BODY, "idea_id": "idea"}, headers=KEY)
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(create, range(2))
    assert first == second
    assert client.post(url, json={**BODY, "idea_id": "idea"}, headers=KEY).json() == first
    changed = {**BODY, "idea_id": "idea", "formats": ["carousel"]}
    assert client.post(url, json=changed, headers=KEY).status_code == 409
    for _ in range(2):
        assert client.get("/api/ideas").json()[0]["project_ids"] == [first["project_id"]]
        project = client.get(f"/api/projects/{first['project_id']}").json()
        run = client.get(f"/api/runs/{first['run_id']}").json()
        assert project["run_id"] == first["run_id"]
        assert run["project_id"] == first["project_id"]
    with db.session_scope() as session:
        assert session.scalars(select(Project)).one().idea_id == "idea"
        assert not session.scalars(select(Run)).one().auto_approve
        assert session.scalars(select(Job)).one().kind == "run.research"
    enqueue.assert_awaited_once()


async def test_approval_is_separate_from_render_and_does_not_survive_edit(studio):
    client, enqueue = studio
    rid = client.post("/api/runs", json={"topic": "Topic"}).json()["run_id"]
    await worker.run_pipeline({}, rid)
    script = client.get(f"/api/runs/{rid}").json()["scripts"][0]
    path = f"/api/scripts/{script['id']}"
    assert client.post(f"{path}/render").status_code == 409
    approve = {"action": "approve", "payload": {"script_id": script["id"], "version": 1}}
    assert client.post(f"/api/runs/{rid}/resume", json=approve).is_success
    enqueue.assert_awaited_once()
    render = client.post(f"{path}/render").json()["render_id"]
    assert client.put(path, json=script["reel_doc"]).is_success
    await worker.render_script({}, script["id"], render)
    assert client.get(f"/api/renders/{render}").json()["status"] == "failed"
    assert client.post(f"/api/runs/{rid}/resume", json=approve).status_code == 409
    assert client.post(f"/api/renders/{render}/publish", json={"platforms":["x"]}).is_error


@pytest.mark.parametrize("formats", [["blog"], ["reel", "carousel"]])
async def test_idea_02_drafts_exact_selected_formats_after_research(studio, formats):
    client, enqueue = studio
    ids = client.post("/api/projects", json={**BODY, "formats": formats}, headers=KEY).json()
    enqueue.assert_awaited_once()
    await worker.run_pipeline({}, ids["run_id"])
    await worker.run_pipeline({}, ids["run_id"])
    assert enqueue.await_count == 2
    name, *args = enqueue.await_args.args
    assert name == "generate_pack"
    await worker.generate_pack({}, *args)
    await worker.generate_pack({}, *args)
    with db.session_scope() as session:
        assert set(session.scalars(select(Asset.kind))) == set(formats)
        assert len(session.scalars(select(AssetVersion)).all()) == len(formats)
        assert session.scalars(select(Job.status)).all() == ["done", "done"]
        for model in (ScriptRow, RenderRow, PostRow):
            assert not session.scalar(select(model))
    pipeline.run_research.assert_called_once()


async def test_research_only_no_orphan_pack_or_legacy_reel(studio):
    client, enqueue = studio
    ids = client.post("/api/projects", json={**BODY, "auto_pack": False}).json()
    await worker.run_pipeline({}, ids["run_id"])
    enqueue.assert_awaited_once()
    with db.session_scope() as session:
        assert session.scalars(select(Job.status)).all() == ["done"]
        assert not session.scalar(select(ScriptRow))


async def test_legacy_explicit_formats_do_not_launch_a_reel(studio):
    client, enqueue = studio
    body = {"topic": "Topic", "auto_approve": True, "formats": ["blog"]}
    rid = client.post("/api/runs", json=body, headers=KEY).json()["run_id"]
    await worker.run_pipeline({}, rid)
    await worker.generate_pack({}, *enqueue.await_args.args[1:])
    assert [item["kind"] for item in client.get("/api/assets").json()] == ["blog"]
    assert client.get(f"/api/runs/{rid}").json()["scripts"] == []


async def test_legacy_auto_approve_and_queued_resume_are_not_consent(studio):
    client, enqueue = studio
    ids = client.post("/api/runs", json={"topic": "Topic", "auto_approve": True}).json()
    rid = ids["run_id"]
    with db.session_scope() as session:
        row = session.get(Run, rid)
        assert not row.auto_approve
        row.auto_approve = True  # historical data
        row.resume_payload = {"action": "approve"}
    await worker.run_pipeline({}, rid)
    await worker.resume_pipeline({}, rid)
    for action in ({}, {"action": "edit"}, {"action": "publish"}):
        assert client.post(f"/api/runs/{rid}/resume", json=action).is_error
    with db.session_scope() as session:
        assert session.get(Run, rid).status == "awaiting_script_approval"
        assert not session.scalar(select(ScriptRow)).approved
        assert not session.scalar(select(RenderRow))
        assert not session.scalar(select(PostRow))
    enqueue.assert_awaited_once()


async def test_unreviewed_queued_work_and_assistant_do_not_dispatch(studio, monkeypatch):
    client, enqueue = studio
    with db.session_scope() as session:
        session.add_all([
            Run(id="r", topic="Topic", status="rendering"),
            ScriptRow(id="s", run_id="r", reel_doc={}, approved=True),
            RenderRow(id="render", script_id="s", status="queued"),
            Asset(id="a", project_id="p", kind="carousel"),
            Job(id="j", kind="asset.render", payload={"asset_id": "a"}),
            Edit(id="e", media_id="m"),
            Job(id="f", kind="footage_render", payload={"edit_id": "e"}),
            PostRow(id="post", render_id="render", platform="x", status="publishing"),
        ])
    adapter = AsyncMock()
    monkeypatch.setattr("kural.assets.render.render_asset", adapter)
    await worker.render_asset({}, "a", "j")
    adapter.assert_not_awaited()
    await worker.render_script({}, "s", "render")
    await worker.footage_render({}, "e", "f")
    assert client.get("/api/jobs/f").json()["status"] == "error"
    assert client.post("/api/edits/e/render").status_code == 409
    assert await worker.publish_scheduled({}) == 0
    with db.session_scope() as session:
        assert await publishing.publish_due(session) == 0
    assert client.post("/api/assets/a/render").is_error
    assert client.post("/api/posts/post/retry").is_error
    for tool in ("render_asset", "schedule_asset", "publish_dry_run"):
        assert (await dispatch(tool, {}))["status"] == "review_required"
    enqueue.assert_not_awaited()


async def test_report_03_cancel_survives_redelivery_and_recovery(studio):
    client, enqueue = studio
    ids = client.post("/api/ideas/idea/project", json={"formats": ["blog"]}).json()
    assert client.post(f"/api/jobs/{ids['job_id']}/cancel").json()["status"] == "cancelled"
    await worker.run_pipeline({}, ids["run_id"])
    await worker.recover_runs({"redis": queue._pool})
    assert client.get(f"/api/runs/{ids['run_id']}").json()["status"] == "cancelled"
    pipeline.run_research.assert_not_called()
    enqueue.assert_awaited_once()


async def test_missing_report_blocks_queued_and_manual_drafting(studio):
    client, enqueue = studio
    ids = client.post("/api/projects", json=BODY).json()
    path = f"/api/projects/{ids['project_id']}/pack"
    assert client.post(path, json=BODY).status_code == 409
    await worker.run_pipeline({}, ids["run_id"])
    with db.session_scope() as session:
        session.delete(session.get(ReportRow, ids["run_id"]))
    with pytest.raises(RuntimeError, match="missing"):
        await worker.generate_pack({}, *enqueue.await_args.args[1:])
    assert client.get("/api/jobs?kind=pack.generate").json()[0]["status"] == "error"
    assert client.get("/api/assets").json() == []


async def test_research_failure_is_terminal_without_draft_job(studio):
    client, enqueue = studio
    ids = client.post("/api/projects", json=BODY).json()
    pipeline.run_research.return_value = {"report": {"summary": "   "}}
    with pytest.raises(RuntimeError, match="empty"):
        await worker.run_pipeline({}, ids["run_id"])
    await worker.recover_runs({"redis": queue._pool})
    assert client.get(f"/api/runs/{ids['run_id']}").json()["status"] == "failed"
    assert [job["status"] for job in client.get("/api/jobs").json()] == ["error"]
    enqueue.assert_awaited_once()


async def test_interrupted_queue_recovers_both_committed_steps(studio):
    client, enqueue = studio
    enqueue.side_effect = RedisConnectionError("offline")
    events._client.publish.side_effect = RedisConnectionError("offline")
    ids = client.post("/api/projects", json=BODY, headers=KEY).json()
    assert client.post("/api/projects", json=BODY, headers=KEY).json() == ids
    transport = AsyncMock()
    await worker.recover_runs({"redis": transport})
    transport.enqueue_job.assert_awaited_once()
    assert transport.enqueue_job.await_args == enqueue.await_args
    await worker.run_pipeline({}, ids["run_id"])
    await worker.recover_runs({"redis": transport})
    assert transport.enqueue_job.await_args == enqueue.await_args
    assert transport.enqueue_job.await_args.args[0] == "generate_pack"
    await worker.generate_pack({}, *transport.enqueue_job.await_args.args[1:])
    await worker.recover_runs({"redis": transport})
    assert transport.enqueue_job.await_count == 2
    assert len(client.get("/api/assets").json()) == 1


@pytest.mark.parametrize("formats", [[], ["invalid"], ["carousel", "invalid"]])
def test_invalid_format_never_expands_to_all(studio, formats):
    client, enqueue = studio
    for url in ("/api/projects", "/api/ideas/idea/project"):
        assert client.post(url, json={**BODY, "formats": formats}).status_code == 422
    assert client.get("/api/projects").json() == []
    enqueue.assert_not_awaited()


def test_distinct_keys_are_intentional_new_work(studio):
    client, enqueue = studio
    url = "/api/ideas/idea/project"
    ids = [client.post(url, json={"formats": ["blog"]}, headers={"Idempotency-Key": key})
           .json()["project_id"] for key in ("one", "two")]
    assert set(client.get("/api/ideas").json()[0]["project_ids"]) == set(ids)
    assert ids[0] != ids[1]
    assert enqueue.await_count == 2


async def test_blog_with_real_research_graph_and_recording_boundaries(studio, monkeypatch):
    client, enqueue = studio
    social = AsyncMock()
    connectors = dict.fromkeys(("hn", "reddit", "linkedin", "x", "youtube"), social)
    monkeypatch.setattr("kural.agents.research.nodes.researcher.get_connectors",
                        lambda _: connectors)
    monkeypatch.setattr("kural.agents.research.nodes.source_router.available_source_types",
                        lambda _: list(connectors))
    source = SearchResult(url="https://docs.example.test/reference", title="Reference",
                          snippet="Hash map collisions", domain="docs.example.test", score=2)
    search = Mock()
    search.search.return_value = [source]
    monkeypatch.setattr(research, "SearxngSearch", lambda **_: search)
    monkeypatch.setattr(research, "fetch_url", lambda url, **_: FetchResult(
        url=url, title=source.title, text="Two keys can land in the same bucket. " * 16))
    monkeypatch.setattr(pipeline, "run_research", research.run_research)
    ids = client.post("/api/ideas/idea/project", json={"formats": ["blog"]}, headers=KEY).json()
    await worker.run_pipeline({}, ids["run_id"])
    run = client.get(f"/api/runs/{ids['run_id']}").json()
    assert run["report"]["summary"] and run["sources"][0]["url"] == source.url
    await worker.generate_pack({}, *enqueue.await_args.args[1:])
    assert [item["kind"] for item in client.get("/api/assets").json()] == ["blog"]
    social.search.assert_not_awaited()
    assert run["scripts"] == run["renders"] == run["posts"] == []


def test_dry_run_history_does_not_count_as_live_results(studio):
    client, enqueue = studio
    with db.session_scope() as session:
        for status in ("published", "dry_run_published"):
            session.add(PostRow(id=status, render_id=status, platform="x", status=status))
            session.add(PostMetric(id=status, post_id=status, views=1))
    assert client.get("/api/analytics/overview").json()["totals"]["views"] == 1
    assert [p["id"] for p in client.get("/api/analytics/posts").json()] == ["published"]
    assert client.get("/api/analytics/posts/dry_run_published").is_success
    enqueue.assert_not_awaited()


def test_report_03_filter_before_paging_and_preserve_legacy(studio):
    client, enqueue = studio
    with db.session_scope() as session:
        for i in range(30):
            session.add(Run(
                id=str(i), topic=f"Topic {i}", project_id="p" if i else None,
                created_at=datetime.now(UTC) - timedelta(days=i),
            ))
        for i, source in enumerate(("github", "web", "github")):
            session.add(SourceRow(id=f"src{i}", run_id="28", source_type=source, url="test"))
    url = "/api/research/runs"
    summary = client.get(url, params={"q": "topic 2", "source": "github", "page_size": 1}).json()
    assert summary["total"] == 1
    assert summary["items"] == [{
        "id": "28", "project_id": "p", "topic": "Topic 28", "status": "queued",
        "created_at": client.get("/api/runs/28").json()["created_at"],
        "source_types": ["github", "web"],
    }]
    assert client.get(url).json()["items"][0]["project_id"] is None
    assert client.get("/api/runs/0").json()["project_id"] is None
    assert client.get(url, params={"page": 2}).json()["items"][0]["id"] == "25"
    scoped = client.get(url, params={"sort": "oldest", "project_id": "p"}).json()
    assert scoped["total"] == 29 and scoped["items"][0]["id"] == "29"
    assert client.get(url, params={"page": 0}).status_code == 422
    enqueue.assert_not_awaited()


async def test_stale_approval_and_duplicate_render_are_rejected(studio):
    client, enqueue = studio
    ids = client.post("/api/projects", json={**BODY, "formats": ["carousel"]}).json()
    await worker.run_pipeline({}, ids["run_id"])
    await worker.generate_pack({}, *enqueue.await_args.args[1:])
    asset = client.get("/api/assets").json()[0]
    path = f"/api/assets/{asset['id']}"
    save = {"expected_version": 1, "doc": asset["doc"]}
    assert client.post(f"{path}/versions", json=save).json()["version"] == 2
    assert client.post(f"{path}/versions", json=save).status_code == 409
    assert client.post(f"{path}/approve", json={"expected_version": 1}).status_code == 409
    assert client.post(f"{path}/approve", json={"expected_version": 2}).is_success
    assert client.post(f"{path}/render", json={"expected_version": 1}).status_code == 409
    first = client.post(f"{path}/render", json={"expected_version": 2}).json()
    second = client.post(f"{path}/render", json={"expected_version": 2}).json()
    assert first["job_id"] == second["job_id"]
    assert enqueue.await_count == 3
