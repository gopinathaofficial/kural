from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from freezegun import freeze_time

from kural.config import get_settings
from kural.public_media import app
from kural.public_media_sign import serializer


@pytest.fixture
def media_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    jobs = tmp_path / "jobs" / "demo"
    jobs.mkdir(parents=True)
    (jobs / "thumb.png").write_bytes(b"png-bytes")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PUBLIC_MEDIA_SECRET", "test-secret")
    get_settings.cache_clear()
    return tmp_path


def test_valid_token_returns_file(media_root: Path) -> None:
    token = serializer().dumps("jobs/demo/thumb.png")
    client = TestClient(app)
    resp = client.get(f"/public/{token}")
    assert resp.status_code == 200
    assert resp.content == b"png-bytes"


def test_expired_token_returns_403(media_root: Path) -> None:
    with freeze_time("2026-01-01 00:00:00") as frozen:
        token = serializer().dumps("jobs/demo/thumb.png")
        frozen.tick(delta=timedelta(seconds=901))
        client = TestClient(app)
        resp = client.get(f"/public/{token}")
    assert resp.status_code == 403


def test_path_traversal_returns_403(media_root: Path) -> None:
    token = serializer().dumps("../../etc/passwd")
    client = TestClient(app)
    resp = client.get(f"/public/{token}")
    assert resp.status_code == 403
