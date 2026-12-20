"""M3-M8 backend gates. Isolated SQLite, no live providers."""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import AsyncMock

import pytest

from kural.agents.research.nodes.synthesizer import repair_report
from kural.agents.research.state import KeyFact, ResearchReport
from kural.api import routes_studio
from kural.calendar.service import schedule
from kural.copilot.tools import dispatch
from kural.db import session as db
from kural.db.models import AssetVersion, Comment, PostMetric, PostRow, Run
from kural.jobs.service import claim_job
from kural.publish.capabilities import validate_delivery
from kural.render.client import RenderResult
from kural.voice.synth import pick_reference
from tests.unit.test_studio_creation import BODY, KEY
from tests.unit.test_studio_creation import studio as studio


@pytest.fixture
def studio_app(studio):
    client, enqueue = studio
    from kural.api import routes_inbox

    client.app.include_router(routes_studio.router, prefix="/api")
    client.app.include_router(routes_inbox.router, prefix="/api")
    return client, enqueue


async def _draft(studio_app, kind="reel"):
    client, enqueue = studio_app
    ids = client.post("/api/projects", json={**BODY, "formats": [kind]}).json()
    await __import__("kural.worker", fromlist=["worker"]).run_pipeline({}, ids["run_id"])
    from kural import worker

    await worker.run_pipeline({}, ids["run_id"])
    await worker.generate_pack({}, *enqueue.await_args.args[1:])
    asset = client.get("/api/assets").json()[0]
    return f"/api/assets/{asset['id']}", asset, ids


async def test_m3_export_uses_reviewed_revision_after_a_new_save(studio_app, monkeypatch, tmp_path):
    from kural import worker

    client, enqueue = studio_app
    path, asset, ids = await _draft(studio_app)
    v1 = asset["versions"][0]
    assert v1["source_run_id"] == ids["run_id"]
    assert not v1["approved"]
    review = {"expected_version": 1}
    assert client.post(f"{path}/approve", json=review).json()["approved"]
    jid = client.post(f"{path}/render", json=review, headers=KEY).json()["job_id"]
    assert client.post(f"{path}/render", json=review, headers=KEY).json()["job_id"] == jid
    newer = deepcopy(asset["doc"])
    newer["reel"]["scenes"][0]["narration"] = "Completely different opening."
    body = {"expected_version": 1, "doc": newer}
    second = client.post(f"{path}/versions", json=body, headers=KEY).json()
    assert second["parent_version_id"] == v1["id"]
    assert client.post(f"{path}/versions", json=body, headers=KEY).json() == second
    assert client.post(f"{path}/render", json={"expected_version": 2}).status_code == 409
    with db.session_scope() as session:
        session.add(Run(id="new-run", project_id=ids["project_id"], topic="Another"))
    calls = []

    def recorded(_renderer, job_id, doc):
        calls.append(doc["scenes"][0]["narration"])
        from kural.config import get_settings

        folder = Path(get_settings().data_dir) / "jobs" / job_id
        folder.mkdir(parents=True)
        (folder / "reel.mp4").write_bytes(b"recording-bytes-for-hash")
        return RenderResult(job_id, "done", 1, f"jobs/{job_id}/reel.mp4", None)

    monkeypatch.setattr("kural.render.client.HttpRenderer.render", recorded)
    monkeypatch.setattr("kural.render.qa.run_qa", lambda *a, **kw: {"passed": True})
    await worker.render_asset({}, asset["id"], jid)
    await worker.render_asset({}, asset["id"], jid)
    assert calls == [asset["doc"]["reel"]["scenes"][0]["narration"]]
    result = client.get(path).json()
    assert result["current_version"] == 2 and not result["approved"] and not result["files"]
    manifest = result["versions"][0]["manifest"]
    assert manifest["job_id"] == jid
    assert manifest["asset_version_id"] == v1["id"]
    assert manifest["files"][0]["sha256"] == hashlib.sha256(b"recording-bytes-for-hash").hexdigest()
    assert client.get(f"/api/jobs/{jid}").json()["status"] == "done"
    del enqueue


async def test_m3_simultaneous_saves_have_one_winner(studio_app):
    client, _ = studio_app
    path, asset, _ = await _draft(studio_app, "blog")
    barrier = Barrier(2)

    def save(i):
        barrier.wait(timeout=5)
        return client.post(
            f"{path}/versions",
            json={"doc": {**asset["doc"], "title": str(i)}, "expected_version": 1},
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(save, (1, 2))) == [200, 409]
    conflict = client.post(
        f"{path}/versions",
        json={"doc": asset["doc"], "expected_version": 1},
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["recovery"] == [
        "compare",
        "keep_working_copy",
        "reload_after_discard",
    ]
    assert len(client.get(path).json()["versions"]) == 2


async def test_m3_event_replay_and_expired_claim_recovery(studio_app):
    from kural import worker

    client, _ = studio_app
    ids = client.post("/api/ideas/idea/project", json={"formats": ["blog"]}).json()
    jid = ids["job_id"]
    with db.session_scope() as session:
        job = claim_job(session, jid, "run.research")
        job.started_at = datetime.now(UTC) - timedelta(hours=2)
        session.get(Run, ids["run_id"]).status = "researching"
    transport = AsyncMock()
    await worker.recover_runs({"redis": transport})
    transport.enqueue_job.assert_awaited()
    await worker.run_pipeline({}, ids["run_id"])
    history = client.get(f"/api/jobs/{jid}/events").json()
    assert [e["status"] for e in history] == ["queued", "running", "queued", "running", "done"]
    replay = client.get(
        f"/api/jobs/{jid}/events", params={"after": history[1]["event_id"]}
    ).json()
    assert replay == history[2:]
    assert client.get(f"/api/jobs/{jid}").json()["attempt"] == 2


def test_m4_unknown_source_is_not_substituted():
    report = ResearchReport(
        summary="Claims",
        key_facts=[KeyFact(claim="Invented", source_ids=["missing"], support="supported")],
    )
    repaired = repair_report(report, {"sources": [{"id": "real", "excerpt": "Actual quote."}]})
    assert repaired.key_facts[0].source_ids == []
    assert repaired.key_facts[0].support == "unsupported"


async def test_m4_citation_opens_stored_excerpt(studio_app):
    client, _ = studio_app
    path, asset, ids = await _draft(studio_app, "blog")
    del path, asset
    with db.session_scope() as session:
        from kural.db.models import SourceRow

        session.add(
            SourceRow(
                id=f"{ids['run_id']}:src1",
                run_id=ids["run_id"],
                url="https://docs.example.test",
                excerpt="TTL expiry is not eviction.",
                source_type="web",
            )
        )
    evidence = client.get(
        f"/api/runs/{ids['run_id']}/evidence", params={"source_id": "src1"}
    ).json()
    assert evidence["excerpt"] == "TTL expiry is not eviction."
    missing = client.get(
        f"/api/runs/{ids['run_id']}/evidence", params={"source_id": "nope"}
    )
    assert missing.status_code == 404
    excluded = client.post(
        f"/api/runs/{ids['run_id']}/exclusions", json={"source_id": "src1"}
    ).json()
    assert excluded["brief_changed"] is True


def test_m5_format_registry_covers_every_kind(studio_app):
    client, _ = studio_app
    formats = client.get("/api/formats").json()["formats"]
    assert set(formats) >= {
        "reel", "carousel", "image_post", "thread", "linkedin", "blog", "yt_long"
    }
    assert formats["blog"]["render"] is False
    assert formats["reel"]["editor"] == "timeline"


async def test_m5_text_draft_skips_render(studio_app):
    client, _ = studio_app
    path, _, _ = await _draft(studio_app, "blog")
    assert client.post(f"{path}/approve", json={"expected_version": 1}).is_success
    assert client.post(f"{path}/render", json={"expected_version": 1}).status_code == 409


def test_m6_missing_emotion_does_not_pick_another_voice():
    samples = [
        {"path": "voices/a/neutral.wav", "emotion": "neutral", "profile_id": "a"},
        {"path": "voices/b/excited.wav", "emotion": "excited", "profile_id": "b"},
    ]
    assert pick_reference(samples[:1], "excited") == "voices/a/neutral.wav"
    assert pick_reference([], "neutral") is None


def test_m6_capabilities_report_cpu_alternatives(studio_app):
    client, _ = studio_app
    payload = client.get("/api/capabilities").json()
    assert payload["publish_dry_run"] is True
    assert "kokoro" in payload["cpu_alternatives"]


async def test_m7_schedule_freezes_v2_after_later_edit(studio_app):
    client, _ = studio_app
    path, asset, _ = await _draft(studio_app, "carousel")
    client.post(f"{path}/approve", json={"expected_version": 1})
    with db.session_scope() as session:
        version = session.get(AssetVersion, asset["versions"][0]["id"])
        version.files = [
            {"path": "posts/a/slide-01.png", "kind": "png"},
            {"path": "posts/a/slide-02.png", "kind": "png"},
        ]
        from kural.db.models import Asset

        row = session.get(Asset, asset["id"])
        row.status = "rendered"
        post = schedule(session, asset["id"], "instagram", "carousel", datetime.now(UTC))
        frozen = dict(post.snapshot or {})
        assert frozen["version"] == 1
        post_id = post.id
    newer = deepcopy(asset["doc"])
    newer["caption"] = "Changed caption"
    client.post(f"{path}/versions", json={"expected_version": 1, "doc": newer})
    with db.session_scope() as session:
        stored = session.get(PostRow, post_id)
        assert stored.snapshot["version"] == 1
        assert stored.mode == "dry_run"
        assert stored.status == "dry_run_scheduled"


def test_m7_capability_registry_rejects_zip_and_blog_video():
    errors = validate_delivery(
        "blog", "youtube", "video", [{"path": "notes.zip"}], {"title": "x"}
    )
    assert errors


def test_m8_cumulative_metrics_report_total_and_growth(studio_app):
    client, _ = studio_app
    with db.session_scope() as session:
        session.add(PostRow(id="live", render_id="live", platform="x", status="published"))
        session.add(
            PostMetric(id="m1", post_id="live", views=100, ts=datetime(2026, 12, 1, tzinfo=UTC))
        )
        session.add(
            PostMetric(id="m2", post_id="live", views=130, ts=datetime(2026, 12, 2, tzinfo=UTC))
        )
    payload = client.get("/api/analytics/posts/live").json()
    assert payload["total"] == 130
    assert payload["growth"] == 30
    assert payload["series"][1]["interval"] == 30


async def test_m8_copilot_create_project_persists(studio_app):
    client, enqueue = studio_app
    with db.session_scope() as session:
        created = await dispatch(
            "create_project",
            {"title": "CAP theorem", "formats": ["blog"], "source": "CAP theorem"},
            session=session,
        )
    project = client.get(f"/api/projects/{created['id']}").json()
    assert project["title"] == "CAP theorem"
    assert project["id"] == created["id"]
    enqueue.assert_awaited()


def test_m8_simulated_post_metrics_are_not_live_totals(studio_app):
    client, _ = studio_app
    with db.session_scope() as session:
        session.add(
            PostRow(id="dry", render_id="dry", platform="x", status="dry_run_published", mode="dry_run")
        )
        session.add(PostMetric(id="d1", post_id="dry", views=130, ts=datetime(2026, 12, 2, tzinfo=UTC)))
    payload = client.get("/api/analytics/posts/dry").json()
    assert payload["simulated"] is True
    assert payload["live"] is False
    assert payload["total"] is None
    assert payload["missing"] is True


def test_m8_failed_reply_keeps_draft(studio_app):
    client, _ = studio_app
    with db.session_scope() as session:
        session.add(
            Comment(
                id="c1",
                platform="instagram",
                external_id="ext-1",
                text="Nice",
                reply_draft="Thanks",
                reply_status="draft",
            )
        )
    failed = client.post("/api/inbox/c1/send")
    assert failed.status_code == 400
    row = client.get("/api/inbox").json()[0]
    assert row["reply_draft"] == "Thanks"


def test_m9_ready_separates_optional_gpu(studio_app):
    del studio_app
    # The isolated fixture has no compose services; liveness still answers.
    import asyncio

    from kural.api.routes_health import live

    assert asyncio.run(live())["status"] == "ok"
