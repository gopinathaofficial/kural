from collections.abc import Iterator

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from kural.api.routes_health import Check, check_http, get_health_checks
from kural.main import create_app


def _const(value: bool) -> Check:
    async def check() -> bool:
        return value

    return check


def _boom() -> Check:
    async def check() -> bool:
        raise ConnectionError("down")

    return check


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def _override(client: TestClient, checks: dict[str, Check]) -> None:
    client.app.dependency_overrides[get_health_checks] = lambda: checks  # type: ignore[attr-defined]


def test_health_all_ok(client: TestClient) -> None:
    _override(
        client,
        {n: _const(True) for n in ("db", "redis", "searxng", "renderer", "gpu", "browser")},
    )
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["db"] is True
    assert body["redis"] is True
    assert body["searxng"] is True
    assert body["renderer"] is True
    assert body["gpu"] is True
    assert body["browser"] is True


def test_health_degraded_when_a_check_fails_or_raises(client: TestClient) -> None:
    _override(
        client,
        {
            "db": _const(True),
            "redis": _boom(),
            "searxng": _const(False),
            "renderer": _const(True),
            "gpu": _const(True),
            "browser": _const(True),
        },
    )
    body = client.get("/api/health").json()
    assert body["status"] == "degraded"
    assert body["redis"] is False
    assert body["searxng"] is False
    assert body["db"] is True


def test_liveness(client: TestClient) -> None:
    assert client.get("/api/health/live").json() == {"status": "ok"}


@respx.mock
async def test_check_http_uses_status_code() -> None:
    respx.get("http://searxng:8080/healthz").mock(return_value=httpx.Response(200))
    respx.get("http://renderer:3100/health").mock(return_value=httpx.Response(503))
    assert await check_http("http://searxng:8080/healthz", 1.0) is True
    assert await check_http("http://renderer:3100/health", 1.0) is False
