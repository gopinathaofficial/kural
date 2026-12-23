"""Sign-in, other-site refusal, and agent limits, against the throwaway database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from kural import auth
from kural.config import get_settings
from kural.main import create_app

GOOD = "correct horse battery"
TOKEN = "agent-token-for-tests-only-123456"


@pytest.fixture
def client(db_session, monkeypatch):
    monkeypatch.setenv("KURAL_AUTH", "1")
    monkeypatch.setenv("KURAL_AGENT_TOKEN", TOKEN)
    monkeypatch.setenv("ALLOWED_HOSTS", '["localhost"]')
    get_settings.cache_clear()
    db_session.execute(text("DELETE FROM owner"))
    db_session.commit()
    auth._failures.clear()
    return TestClient(create_app(), base_url="http://localhost:8000")


def test_first_visit_sets_the_password_once(client):
    assert client.get("/api/auth/status").json() == {
        "enabled": True, "configured": False, "signed_in": False}
    assert client.get("/api/jobs").status_code == 401
    assert client.post("/api/auth/setup", json={"password": "short"}).status_code == 422
    assert client.post("/api/auth/setup", json={"password": GOOD}).status_code == 204
    assert client.get("/api/jobs").status_code == 200
    assert client.post("/api/auth/setup", json={"password": GOOD + "2"}).status_code == 409


def test_wrong_passwords_are_slowed_and_sign_out_ends_old_cookies(client):
    client.post("/api/auth/setup", json={"password": GOOD})
    old = client.cookies.get(auth.COOKIE)
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set(auth.COOKIE, old)
    assert client.get("/api/jobs").status_code == 401
    client.cookies.clear()
    client.cookies.set(auth.COOKIE, "forged")
    assert client.get("/api/jobs").status_code == 401
    for _ in range(auth.TRIES):
        assert client.post("/api/auth/login", json={"password": "nope"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": GOOD}).status_code == 429
    auth._failures.clear()
    assert client.post("/api/auth/login", json={"password": GOOD}).status_code == 204


def test_other_sites_and_unknown_hosts_are_refused(client):
    client.post("/api/auth/setup", json={"password": GOOD})
    evil = {"Origin": "http://localhost:3000"}
    assert client.post("/api/jobs/ping", headers=evil).status_code == 403
    assert client.get("/api/jobs", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/health/live", headers={"Host": "evil.example"}).status_code == 400


def test_agents_read_but_cannot_change_or_approve(client):
    header = {"Authorization": f"Bearer {TOKEN}"}
    assert client.get("/api/jobs", headers=header).status_code == 200
    assert client.post("/api/assets/x/approve", headers=header).status_code == 403
    assert client.get("/api/jobs", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_every_route_but_the_open_ones_needs_sign_in(client):
    schema = client.app.openapi()["paths"]
    seen = 0
    for path, methods in schema.items():
        if path in auth.OPEN:
            continue
        for method in methods:
            reply = client.request(method, path.replace("{", "").replace("}", ""))
            assert reply.status_code == 401, (method, path)
            seen += 1
    assert seen > 100
