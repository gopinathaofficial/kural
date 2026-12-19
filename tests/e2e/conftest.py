import os

import httpx
import pytest

API_URL = os.environ.get("KURAL_E2E_API_URL", "http://localhost:8000")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "e2e: runs against a live docker compose stack")


@pytest.fixture(scope="session")
def api() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=30)
