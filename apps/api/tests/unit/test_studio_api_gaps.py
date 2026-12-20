"""Additive studio API contracts. Isolated SQLite, no live providers or user DB."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from kural.api import (
    routes_accounts,
    routes_analytics,
    routes_calendar,
    routes_edits,
    routes_jobs,
    routes_kb,
    routes_media,
    routes_projects,
    routes_publish,
    routes_voice,
)
from kural.config import get_settings
from kural.db import session as db
from kural.db.base import Base
from kural.db.models import (
    Asset,
    AssetVersion,
    Edit,
    Job,
    KbChunk,
    KbDocument,
    Media,
    PlatformAccount,
    PostMetric,
    PostRow,
    Project,
    VoiceProfile,
    VoiceSample,
)
from kural.edit.schema import Edl


@compiles(JSONB, "sqlite")
@compiles(ARRAY, "sqlite")
def _json(*args, **kwargs):
    return "JSON"


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PUBLISH_DRY_RUN", "true")
    get_settings.cache_clear()
    engine = create_engine(f"sqlite:///{tmp_path}/isolated.sqlite")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "_engine", engine)
    monkeypatch.setattr(db, "_factory", sessionmaker(engine, expire_on_commit=False))
    notify = AsyncMock()
    monkeypatch.setattr("kural.api.routes_edits.notify_work", notify)
    app = FastAPI()
    for module in (
        routes_voice,
        routes_media,
        routes_projects,
        routes_calendar,
        routes_accounts,
        routes_kb,
        routes_analytics,
        routes_edits,
        routes_jobs,
        routes_publish,
    ):
        app.include_router(module.router, prefix="/api")
    try:
        yield TestClient(app), tmp_path, notify
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_voice_samples_survive_reload_and_profile_delete_is_local(api):
    client, data_dir, _notify = api
    created = client.post(
        "/api/voice/profiles",
        json={
            "name": "Gopinath",
            "engine": "chatterbox",
            "consent": {
                "name": "Gopinath",
                "statement": "This is my own voice and I consent to cloning it locally.",
            },
        },
    )
    assert created.status_code == 200, created.text
    profile_id = created.json()["id"]
    sample_dir = Path(data_dir) / "voices" / profile_id / "neutral"
    sample_dir.mkdir(parents=True)
    wav = sample_dir / "take.wav"
    wav.write_bytes(b"RIFF....WAVEfmt local-sample")
    with db.session_scope() as session:
        session.add(
            VoiceSample(
                id="sample-1",
                profile_id=profile_id,
                emotion="neutral",
                path=f"voices/{profile_id}/neutral/take.wav",
                duration_s=1.2,
                prompt_text="A Redis key can expire.",
                qa={"ok": True},
            )
        )
        session.add(Project(id="proj-voice", title="Uses clone", brief={"voice": profile_id}))
    listed = client.get(f"/api/voice/profiles/{profile_id}/samples")
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) == 1
    assert rows[0]["id"] == "sample-1"
    assert rows[0]["url"] == "/api/voice/samples/sample-1/file"
    assert rows[0]["local_only"] is True
    replay = client.get("/api/voice/samples/sample-1/file")
    assert replay.status_code == 200
    assert replay.content.startswith(b"RIFF")
    detail = client.get(f"/api/voice/profiles/{profile_id}").json()
    assert detail["samples"][0]["id"] == "sample-1"
    assert detail["dependents"][0]["project_id"] == "proj-voice"
    source = sample_dir / "sample-1.src.wav"
    converted = sample_dir / "sample-1.wav"
    denoised = sample_dir / "sample-1.dn.wav"
    preview_dir = Path(data_dir) / "voices" / profile_id / "previews"
    preview_dir.mkdir(parents=True)
    preview = preview_dir / "audition.wav"
    source.write_bytes(b"RIFF-source")
    converted.write_bytes(b"RIFF-converted")
    denoised.write_bytes(b"RIFF-denoised")
    preview.write_bytes(b"RIFF-preview")
    sample_deleted = client.delete("/api/voice/samples/sample-1")
    assert sample_deleted.status_code == 204
    assert not wav.exists()
    assert not source.exists()
    assert not converted.exists()
    assert not denoised.exists()
    assert not preview.exists()
    wav.write_bytes(b"RIFF....WAVEfmt local-sample")
    with db.session_scope() as session:
        session.add(
            VoiceSample(
                id="sample-1",
                profile_id=profile_id,
                emotion="neutral",
                path=f"voices/{profile_id}/neutral/take.wav",
                duration_s=1.2,
                prompt_text="A Redis key can expire.",
                qa={"ok": True},
            )
        )
    deleted = client.delete(f"/api/voice/profiles/{profile_id}")
    assert deleted.status_code == 200, deleted.text
    body = deleted.json()
    assert body["status"] == "deleted"
    assert body["deleted_samples"] == ["sample-1"]
    assert body["local_only"] is True
    assert client.get(f"/api/voice/profiles/{profile_id}").status_code == 404
    assert client.get(f"/api/voice/profiles/{profile_id}/samples").status_code == 404
    assert not wav.exists()


def test_builtin_voice_profile_cannot_be_deleted(api):
    client, _data_dir, _notify = api
    with db.session_scope() as session:
        session.add(
            VoiceProfile(
                id="michael",
                name="Michael",
                engine="kokoro",
                base_voice="am_michael",
                consent=None,
            )
        )
    refused = client.delete("/api/voice/profiles/michael")
    assert refused.status_code == 409
    assert client.get("/api/voice/profiles/michael").status_code == 200


def test_calendar_schedule_returns_frozen_dry_run_snapshot(api):
    client, _data_dir, _notify = api
    when = datetime.now(UTC) + timedelta(days=1)
    with db.session_scope() as session:
        session.add(Project(id="proj-cal", title="Redis eviction", brief={}))
        session.add(
            Asset(
                id="asset-cal",
                project_id="proj-cal",
                kind="carousel",
                status="rendered",
                current_version=2,
                title="Redis eviction",
            )
        )
        session.add(
            AssetVersion(
                id="ver-cal",
                asset_id="asset-cal",
                version=2,
                doc={"caption": "Frozen caption", "slides": [{}, {}]},
                files=[
                    {"path": "posts/a/slide-01.png", "kind": "png"},
                    {"path": "posts/a/slide-02.png", "kind": "png"},
                ],
                approved=True,
            )
        )
        session.add(
            PlatformAccount(
                id="acct-ig",
                platform="instagram",
                account_id="ig-1",
                display_name="Studio IG",
            )
        )
    scheduled = client.post(
        "/api/calendar",
        json={
            "asset_id": "asset-cal",
            "platform": "instagram",
            "format": "carousel",
            "at": when.isoformat(),
            "account_id": "acct-ig",
            "caption_variant": {"caption": "Frozen caption"},
        },
    )
    assert scheduled.status_code == 200, scheduled.text
    body = scheduled.json()
    assert body["status"] == "dry_run_scheduled"
    assert body["mode"] == "dry_run"
    assert body["account_id"] == "acct-ig"
    assert body["snapshot"]["version"] == 2
    assert body["snapshot"]["mode"] == "dry_run"
    assert body["snapshot"]["account_id"] == "acct-ig"
    assert body["publish_dry_run"] is True
    listed = client.get(
        "/api/calendar",
        params={
            "from": (when - timedelta(days=1)).isoformat(),
            "to": (when + timedelta(days=1)).isoformat(),
        },
    ).json()
    match = next(row for row in listed["posts"] if row["id"] == body["id"])
    assert match["snapshot"]["version"] == 2
    assert match["mode"] == "dry_run"
    assert match["account_id"] == "acct-ig"
    fetched = client.get(f"/api/calendar/{body['id']}").json()
    assert fetched["snapshot"]["doc"]["caption"] == "Frozen caption"
    with db.session_scope() as session:
        stored = session.get(PostRow, body["id"])
        assert stored is not None
        assert stored.mode == "dry_run"
        version = session.get(AssetVersion, "ver-cal")
        assert version is not None
        version.doc = {"caption": "Newer draft", "slides": [{}, {}]}
        session.add(
            AssetVersion(
                id="ver-cal-3",
                asset_id="asset-cal",
                version=3,
                doc={"caption": "Newer draft"},
                files=[],
                approved=False,
            )
        )
        asset = session.get(Asset, "asset-cal")
        assert asset is not None
        asset.current_version = 3
    frozen = client.get(f"/api/calendar/{body['id']}").json()
    assert frozen["snapshot"]["version"] == 2
    assert frozen["snapshot"]["doc"]["caption"] == "Frozen caption"


def test_calendar_lists_rendered_revisions_as_ready(api):
    client, _data_dir, _notify = api
    with db.session_scope() as session:
        session.add(Project(id="proj-ready", title="Redis eviction", brief={}))
        session.add(
            Asset(
                id="asset-reel-ready",
                project_id="proj-ready",
                kind="reel",
                status="rendered",
                current_version=2,
                title="Redis reel",
            )
        )
        session.add(
            AssetVersion(
                id="ver-reel-ready",
                asset_id="asset-reel-ready",
                version=2,
                doc={"caption": "Ready reel"},
                files=[{"path": "reels/a/out.mp4", "kind": "mp4"}],
                approved=True,
            )
        )
        session.add(
            Asset(
                id="asset-carousel-ready",
                project_id="proj-ready",
                kind="carousel",
                status="rendered",
                current_version=1,
                title="Redis carousel",
            )
        )
        session.add(
            AssetVersion(
                id="ver-carousel-ready",
                asset_id="asset-carousel-ready",
                version=1,
                doc={"caption": "Ready carousel", "slides": [{}, {}]},
                files=[
                    {"path": "posts/a/slide-01.png", "kind": "png"},
                    {"path": "posts/a/slide-02.png", "kind": "png"},
                ],
                approved=True,
            )
        )
        session.add(
            Asset(
                id="asset-draft",
                project_id="proj-ready",
                kind="reel",
                status="draft",
                current_version=1,
                title="Unreviewed reel",
            )
        )
        session.add(
            AssetVersion(
                id="ver-draft",
                asset_id="asset-draft",
                version=1,
                doc={"caption": "Draft"},
                files=[],
                approved=False,
            )
        )
    listed = client.get("/api/calendar").json()
    ready_ids = {row["id"] for row in listed["unscheduled"]}
    assert ready_ids == {"asset-reel-ready", "asset-carousel-ready"}


def test_attach_media_to_project(api):
    client, _data_dir, _notify = api
    with db.session_scope() as session:
        session.add(Project(id="proj-media", title="Footage project", brief={}))
        session.add(
            Media(
                id="media-1",
                kind="video",
                filename="demo.mp4",
                path="media/media-1/original.mp4",
            )
        )
    attached = client.post("/api/projects/proj-media/media", json={"media_id": "media-1"})
    assert attached.status_code == 200, attached.text
    assert attached.json()["status"] == "attached"
    listed = client.get("/api/projects/proj-media/media").json()
    assert listed["media_ids"] == ["media-1"]
    assert listed["media"][0]["filename"] == "demo.mp4"
    detail = client.get("/api/media/media-1").json()
    assert detail["project_ids"] == ["proj-media"]
    alias = client.post("/api/media/media-1/attach", json={"project_id": "proj-media"})
    assert alias.status_code == 200
    project = client.get("/api/projects/proj-media").json()
    assert project["attached_media_ids"] == ["media-1"]


def test_knowledge_usage_and_exclusions(api):
    client, _data_dir, _notify = api
    with db.session_scope() as session:
        session.add(
            Project(
                id="proj-kb",
                title="Redis notes",
                brief={"topic": "Redis eviction", "kb": "kb-1"},
            )
        )
        session.add(
            KbDocument(
                id="kb-1",
                kind="file",
                title="Redis eviction notes",
                source="notes.md",
                meta={},
            )
        )
        session.add(KbChunk(id="chunk-1", doc_id="kb-1", ord=0, text="Eviction frees memory."))
    listed = client.get("/api/kb/documents").json()
    doc = next(row for row in listed if row["id"] == "kb-1")
    assert doc["ingestion_state"] == "ready"
    assert doc["usage_count"] >= 1
    assert doc["usage"][0]["id"] == "proj-kb"
    excluded = client.post(
        "/api/kb/documents/kb-1/exclusions",
        json={"excluded": True, "project_id": "proj-kb"},
    )
    assert excluded.status_code == 200, excluded.text
    assert excluded.json()["exclusions"]["excluded_project_ids"] == ["proj-kb"]
    detail = client.get("/api/kb/documents/kb-1").json()
    assert detail["exclusions"]["excluded_project_ids"] == ["proj-kb"]
    deleted = client.delete("/api/kb/documents/kb-1")
    assert deleted.status_code == 200
    assert deleted.json()["usage"][0]["id"] == "proj-kb"


def test_analytics_overview_reports_last_sync(api):
    client, _data_dir, _notify = api
    stamp = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
    with db.session_scope() as session:
        session.add(PostRow(id="live-1", render_id="live-1", platform="x", status="published"))
        session.add(
            PostRow(
                id="dry-1",
                render_id="dry-1",
                platform="x",
                status="dry_run_published",
                mode="dry_run",
            )
        )
        session.add(PostMetric(id="m-live", post_id="live-1", views=130, ts=stamp))
        session.add(
            PostMetric(id="m-dry", post_id="dry-1", views=999, ts=stamp + timedelta(hours=1))
        )
    overview = client.get("/api/analytics/overview?range=28d").json()
    assert overview["last_sync"] == stamp.isoformat()
    assert overview["coverage"]["live_posts"] == 1
    assert overview["coverage"]["with_metrics"] == 1
    assert "Dry-run" in overview["definition"]
    status = client.get("/api/analytics/sync").json()
    assert status["last_sync"] == stamp.isoformat()
    assert overview["totals"]["views"] == 130


def test_autoedit_render_exposes_job_status_and_project_export(api):
    client, data_dir, notify = api
    edl = Edl(media_id="media-edit", words=[], segments=[]).model_dump()
    with db.session_scope() as session:
        session.add(
            Project(
                id="proj-edit",
                title="Auto edit",
                brief={"attached_media_ids": ["media-edit"]},
            )
        )
        session.add(
            Media(
                id="media-edit",
                kind="video",
                filename="talk.mp4",
                path="media/media-edit/original.mp4",
            )
        )
        session.add(
            Edit(
                id="edit-1",
                media_id="media-edit",
                edl=edl,
                version=1,
                status="draft",
            )
        )
    queued = client.post("/api/edits/edit-1/render?reviewed_version=1")
    assert queued.status_code == 200, queued.text
    body = queued.json()
    assert body["job_id"]
    assert body["status"] == "queued"
    assert body["project_id"] == "proj-edit"
    assert body["export"]["job_id"] == body["job_id"]
    notify.assert_awaited()
    status = client.get("/api/edits/edit-1/render").json()
    assert status["job_id"] == body["job_id"]
    assert status["status"] == "queued"
    output = Path(data_dir) / "edits" / "edit-1" / "v1" / "output.mp4"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"fake-mp4")
    with db.session_scope() as session:
        job = session.get(Job, body["job_id"])
        assert job is not None
        job.status = "done"
        job.progress = 1.0
        job.result = {
            "edit_id": "edit-1",
            "output_path": "edits/edit-1/v1/output.mp4",
            "output_url": "/api/files/edits/edit-1/v1/output.mp4",
            "project_id": "proj-edit",
            "asset_id": "asset-export",
            "qa": {"passed": True},
        }
        edit = session.get(Edit, "edit-1")
        assert edit is not None
        edit.status = "done"
        edit.output_path = "edits/edit-1/v1/output.mp4"
        edit.asset_id = "asset-export"
        session.add(
            Asset(
                id="asset-export",
                project_id="proj-edit",
                kind="reel",
                status="rendered",
                current_version=1,
                title="talk.mp4",
            )
        )
    done = client.get("/api/edits/edit-1/render").json()
    assert done["status"] == "done"
    assert done["output_url"] == "/api/files/edits/edit-1/v1/output.mp4"
    assert done["project_id"] == "proj-edit"
    assert done["asset_id"] == "asset-export"
    assert done["result"]["qa"]["passed"] is True
    edit_detail = client.get("/api/edits/edit-1").json()
    assert edit_detail["export"]["output_url"] == done["output_url"]
    download = client.get("/api/files/edits/edit-1/v1/output.mp4")
    assert download.status_code == 200
