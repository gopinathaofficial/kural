from fastapi.testclient import TestClient

from kural_gpu.app import app


def test_status_empty_queue() -> None:
    client = TestClient(app)
    body = client.get("/status").json()
    assert body == {"loaded": None, "queue": []}
