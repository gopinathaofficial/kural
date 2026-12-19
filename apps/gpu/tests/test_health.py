from fastapi.testclient import TestClient

from kural_gpu.app import app


def test_status_reports_engines_and_queue() -> None:
    client = TestClient(app)
    body = client.get("/status").json()
    assert "engines" in body
    assert "gpu" in body
    assert body["queue"] == []
    names = {row["name"] for row in body["engines"]}
    assert {"voice", "embed", "asr", "vision", "image"} <= names
