"""Shot-list routes against an isolated sqlite DB. No services, no network."""

import socket
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from kural import events, queue
from kural.api import routes_visuals
from kural.config import get_settings
from kural.db import session as db
from kural.db.base import Base
from kural.db.models import RenderRow, Run, ScriptRow
from tests.unit.visuals.test_director import _reel


@compiles(JSONB, "sqlite")
@compiles(ARRAY, "sqlite")
def _json(*args, **kwargs):
    return "JSON"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    engine = create_engine(f"sqlite:///{tmp_path}/v.sqlite")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "_engine", engine)
    monkeypatch.setattr(db, "_factory", sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(events, "_client", Mock())
    pool = AsyncMock()
    monkeypatch.setattr(queue, "_pool", pool)
    monkeypatch.setattr(socket.socket, "connect", Mock(side_effect=AssertionError("network")))
    app = FastAPI()
    app.include_router(routes_visuals.router, prefix="/api")
    with db.session_scope() as session:
        session.add(Run(id="r", topic="T", status="awaiting_script_approval"))
        session.add(ScriptRow(id="s", run_id="r", reel_doc=_reel(), version=1))
    try:
        yield TestClient(app), pool.enqueue_job
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_propose_edit_lock_reroll_approve(client):
    http, enqueue = client
    proposed = http.post("/api/scripts/s/visuals/propose")
    assert proposed.status_code == 200, proposed.text
    body = proposed.json()
    assert body["version"] == 2
    assert all(s["visual"] for s in body["shots"])
    first = body["shots"][0]["visual"]

    locked = http.put("/api/scripts/s/scenes/s1/visual", json={**first, "locked": True})
    assert locked.status_code == 200
    assert http.post("/api/scripts/s/scenes/s1/visual/reroll").status_code == 409

    again = http.post("/api/scripts/s/visuals/propose").json()
    assert again["shots"][0]["locked"] is True

    rerolled = http.post("/api/scripts/s/scenes/s2/visual/reroll", json={"variant": 2})
    assert rerolled.status_code == 200
    bad = http.put("/api/scripts/s/scenes/s2/visual", json={"camera": [{"move": "nope"}]})
    assert bad.status_code == 400

    stale = http.post("/api/scripts/s/visuals/approve", json={"version": 1})
    assert stale.status_code == 409
    current = http.get("/api/scripts/s/visuals").json()["version"]
    done = http.post("/api/scripts/s/visuals/approve", json={"version": current, "render": True})
    assert done.status_code == 200 and done.json()["render_id"]
    enqueue.assert_awaited_once()
    with db.session_scope() as session:
        script = session.get(ScriptRow, "s")
        assert script.approved and script.reviewed_version == script.version
        assert session.query(RenderRow).count() == 1


def test_editing_a_shot_clears_approval(client):
    http, _ = client
    http.post("/api/scripts/s/visuals/propose")
    version = http.get("/api/scripts/s/visuals").json()["version"]
    http.post("/api/scripts/s/visuals/approve", json={"version": version})
    http.put("/api/scripts/s/scenes/s3/visual", json=None)
    with db.session_scope() as session:
        assert not session.get(ScriptRow, "s").approved
