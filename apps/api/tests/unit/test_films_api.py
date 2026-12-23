"""The film API with a pretend runner on the other end of the link."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

TOKEN = "t" * 32
HOST = {"Host": "localhost:8000"}  # the test client would say "testserver" for sockets


@pytest.fixture
def app_client(db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("KURAL_RUNNER_TOKEN", TOKEN)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KURAL_AUTH", "1")
    from kural.config import get_settings
    from kural.main import create_app

    get_settings.cache_clear()
    db_session.execute(text("TRUNCATE owner, films, film_events"))
    db_session.commit()
    with TestClient(create_app(), base_url="http://localhost:8000") as client:
        client.post("/api/auth/setup", json={"password": "long enough one"})
        yield client
    get_settings.cache_clear()


def event(seq: int, kind: str, **detail: Any) -> dict[str, Any]:
    return {"seq": seq, "at": datetime.now(UTC).isoformat(), "who": "claude", "piece": None,
            "kind": kind, "text": "ls", "detail": {"turn": "t1", "ms": 5, "ok": True, **detail}}


def answer(link: Any, reply: dict[str, Any] | None = None) -> dict[str, Any]:
    order: dict[str, Any] = link.receive_json()
    link.send_json({"type": "reply", "ask": order["ask"], **(reply or {})})
    return order


def run(client: TestClient, link: Any, method: str, path: str, body: Any,
        reply: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    import threading

    out: list[Any] = []
    caller = threading.Thread(target=lambda: out.append(client.request(method, path, json=body)))
    caller.start()
    order = answer(link, reply)
    caller.join(10)
    return out[0], order


def test_film_from_start_to_files(app_client: TestClient, tmp_path: Path,
                                  db_session: Session) -> None:
    from kural.db.models import TraceSpan

    topic = {"topic": "Why is the sky blue?"}
    assert app_client.post("/api/films", json=topic).status_code == 503
    headers = {**HOST, "Authorization": f"Bearer {TOKEN}"}
    with app_client.websocket_connect("/api/runner/link", headers=headers) as link:
        assert link.receive_json() == {"type": "known", "films": {}}
        refused, _ = run(app_client, link, "POST", "/api/films", topic, {"error": "No room"})
        assert refused.status_code == 409 and app_client.get("/api/films").json() == []
        made, order = run(app_client, link, "POST", "/api/films", topic)
        film = made.json()
        assert order["type"] == "start" and order["film"] == film["id"]
        link.send_json({"type": "film", "film": film["id"], "state": {
            "stage": "storyboard", "status": "you", "folder": "sky"}})
        rows = [event(1, "run", output=f"KEY=sk-{'a' * 24}"), event(2, "turn", prompt="go")]
        link.send_json({"type": "events", "film": film["id"], "events": rows})
        link.send_json({"type": "events", "film": film["id"], "events": rows})
        acted, order = run(app_client, link, "POST", f"/api/films/{film['id']}/act",
                           {"action": "approve"})
        assert order["action"] == "approve" and acted.json()["status"] == "you"
    spans = list(db_session.scalars(select(TraceSpan).where(TraceSpan.run_id == film["id"])))
    step, turn = sorted(spans, key=lambda s: s.kind, reverse=True)
    assert (step.kind, turn.kind, step.parent_id) == ("tool", "agent", turn.span_id)
    assert "sk-a" not in str(step.attrs)

    files, give = f"/api/films/{film['id']}/files", f"/api/runner/files/{film['id']}"
    assert app_client.put(f"{give}/a/b.svg", content=b"<svg/>").status_code == 401
    key = {"Authorization": f"Bearer {TOKEN}"}
    assert app_client.put(f"{give}/a/b.svg", content=b"<svg/>", headers=key).status_code == 204
    shown = app_client.get(f"{files}/a/b.svg")
    assert shown.text == "<svg/>" and "sandbox" in shown.headers["content-security-policy"]
    for bad in ("notes.md", "%2e%2e/%2e%2e/x.jpg", "%2fetc/x.jpg"):
        assert app_client.put(f"{give}/{bad}", content=b"x", headers=key).status_code == 404, bad
        assert app_client.get(f"{files}/{bad}").status_code == 404, bad
    assert app_client.get(f"{files}/none.jpg").status_code == 404


def test_only_the_right_people_get_in(app_client: TestClient) -> None:
    for headers in (HOST, {**HOST, "Authorization": "Bearer wrong"}):
        with pytest.raises(WebSocketDisconnect) as refused, app_client.websocket_connect(
                "/api/runner/link", headers=headers):
            pass
        assert refused.value.code == 4401
    # The runner's key opens the link and nothing else.
    app_client.cookies.clear()
    key = {**HOST, "Authorization": f"Bearer {TOKEN}"}
    assert app_client.get("/api/films", headers=key).status_code == 401
    with pytest.raises(WebSocketDisconnect), app_client.websocket_connect(
            "/api/terminal?who=claude", headers=key):
        pass


def test_other_sites_cannot_open_a_terminal(app_client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect), app_client.websocket_connect(
            "/api/terminal?who=claude", headers={**HOST, "Origin": "http://evil.example"}):
        pass
