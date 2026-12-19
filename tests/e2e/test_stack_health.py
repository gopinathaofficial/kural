import httpx
import pytest

pytestmark = pytest.mark.e2e


def test_all_services_healthy(api: httpx.Client) -> None:
    assert api.get("/api/health").json() == {
        "status": "ok",
        "db": True,
        "redis": True,
        "searxng": True,
        "renderer": True,
    }
