"""One trace across the queue, no secrets on disk, and a history that cannot be edited."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from kural import queue
from kural.config import get_settings
from kural.db.models import AuditEvent, TraceSpan
from kural.main import create_app
from kural.telemetry import query, redact, trace
from kural.telemetry.jobs import traced_job

PLANTED = "sk-planted0123456789abcdefXYZ"


class FakeRedis:
    def __init__(self):
        self.data, self.jobs = {}, []

    async def set(self, key, value, ex=None):
        self.data[key] = value.encode()

    async def get(self, key):
        return self.data.get(key)

    async def enqueue_job(self, name, *args, _job_id=None):
        self.jobs.append((name, args, _job_id))


@pytest.fixture
def tracing(db_session, monkeypatch, tmp_path):
    monkeypatch.setenv("KURAL_TRACING", "1")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GITHUB_TOKEN", "plainlookingvalue")
    get_settings.cache_clear()
    redact._known.cache_clear()
    monkeypatch.setattr(trace, "_provider", None)
    trace.configure_tracing("api")
    db_session.execute(text("DELETE FROM trace_spans"))
    db_session.commit()
    yield db_session, tmp_path
    trace._provider.shutdown()
    monkeypatch.setattr(trace, "_provider", None)
    redact._known.cache_clear()


async def test_trace_follows_a_request_into_the_worker(tracing, monkeypatch):
    session, _ = tracing
    redis = FakeRedis()

    async def pool():
        return redis

    monkeypatch.setattr(queue, "get_pool", pool)

    async def run_pipeline(ctx, run_id):
        with trace.span("llm", "script_writer", prompt=f"use {PLANTED}\x00"):
            raise RuntimeError(f"model refused key={PLANTED}")

    with trace.span("http", "POST /api/runs"):
        await queue.notify_work("r1", "run_pipeline", "r1")
    _, args, job_id = redis.jobs[0]
    with pytest.raises(RuntimeError):
        await traced_job(run_pipeline)({"redis": redis, "job_id": job_id}, *args)
    trace.flush()
    spans = session.scalars(select(TraceSpan).order_by(TraceSpan.started_at)).all()
    assert [item.kind for item in spans] == ["http", "job", "llm"]
    assert len({item.trace_id for item in spans}) == 1
    assert spans[1].parent_id == spans[0].span_id and spans[2].parent_id == spans[1].span_id
    assert spans[2].run_id == "r1" and spans[2].status == "error"
    summary = query.summarize(spans)
    assert "3 steps, 2 failed" in summary and "FAILED: model refused" in summary
    assert PLANTED not in summary + json.dumps([item.attrs for item in spans])
    found = query.search_traces(session, "refused", status="error")
    assert found[0]["run_id"] == "r1" and found[0]["name"] == "POST /api/runs"


def test_changes_are_audited_without_secrets_and_cannot_be_edited(tracing):
    session, folder = tracing
    client = TestClient(create_app())
    long = "words " * 2000
    body = {"title": f"token={PLANTED}", "apiKey": "abc123secret", "note": "plainlookingvalue",
            "nested": {"refresh_token": "zzz"}, "long": long}
    reply = client.post("/api/ideas/none/project", json=body)
    assert reply.status_code >= 400
    client.post("/api/auth/login", json={"password": "my own password"})
    trace.flush()
    tid = reply.headers["x-trace-id"]
    events = session.scalars(select(AuditEvent).where(AuditEvent.trace_id == tid)).all()
    assert len(events) == 1 and events[0].action == "POST /api/ideas/{idea_id}/project"
    assert events[0].outcome != "ok"
    dump = json.dumps([e.detail for e in session.scalars(select(AuditEvent))])
    dump += json.dumps([s.attrs for s in session.scalars(select(TraceSpan))])
    dump += "".join(p.read_text() for p in folder.rglob("*.txt"))
    for secret in (PLANTED, "abc123secret", "plainlookingvalue", "zzz", "my own password"):
        assert secret not in dump
    assert "$text" in dump
    for sql in ("UPDATE audit_events SET actor='x'", "DELETE FROM audit_events",
                "TRUNCATE audit_events"):
        with pytest.raises(DBAPIError, match="add-only"):
            session.execute(text(sql))
        session.rollback()


def test_text_files_stay_inside_the_trace_folder(tracing):
    _, folder = tracing
    (folder / "private.txt").write_text("no")
    client = TestClient(create_app())
    assert client.get("/api/traces/text", params={"file": "traces/../private.txt"}).is_error
    saved = trace.store_text("full reply")
    assert client.get("/api/traces/text", params={"file": saved["file"]}).text == "full reply"


def test_ordinary_text_is_left_alone():
    for value in ("The secret of good caching is keys", "prompt_tokens", "max_tokens: 400000"):
        assert redact.redact_text(value) == value
    assert redact.redact({"prompt_tokens": 12, "code": "x = 1"}) == {
        "prompt_tokens": 12, "code": "x = 1"}


def test_old_traces_expire(tracing):
    from datetime import UTC, datetime, timedelta

    session, folder = tracing
    with trace.span("tool", "old"):
        pass
    trace.store_text("old text")
    trace.flush()
    assert query.expire(session) == 0
    later = datetime.now(UTC) + timedelta(days=query.KEEP_DAYS + 1)
    assert query.expire(session, later) == 1
    assert not list(folder.rglob("*.txt"))


def test_plain_page_views_are_hidden_unless_they_fail(tracing):
    session, _ = tracing
    client = TestClient(create_app())
    client.get("/api/jobs")
    client.post("/api/jobs/ping")
    trace.flush()
    names = {row["name"] for row in client.get("/api/traces").json()}
    assert "POST /api/jobs/ping" in names and "GET /api/jobs" not in names
    every = {row["name"] for row in client.get("/api/traces", params={"views": True}).json()}
    assert "GET /api/jobs" in every
