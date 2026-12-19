import httpx
import pytest

pytestmark = pytest.mark.e2e


def test_all_services_healthy(api: httpx.Client) -> None:
    body = api.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["db"] is True
    assert body["redis"] is True
    assert body["searxng"] is True
    assert body["renderer"] is True
    assert body["gpu"] is True
    assert body["browser"] is True
