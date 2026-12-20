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


def test_health_reports_asr_separately_from_cuda(monkeypatch) -> None:
    monkeypatch.setattr(
        "kural_gpu.app.probe_cuda",
        lambda: {"cuda": True, "device": "Fake GPU", "vram_total_mb": 12282},
    )
    monkeypatch.setattr(
        "kural_gpu.app.manager.asr_health",
        lambda: {
            "ok": False,
            "error": "Could not load library libcudnn_ops_infer.so.8",
            "detail": "Could not load library libcudnn_ops_infer.so.8",
            "running": False,
        },
    )
    client = TestClient(app)
    body = client.get("/health").json()
    assert body["cuda"] is True
    assert body["asr"]["ok"] is False
    assert body["status"] == "degraded"
    assert "libcudnn_ops_infer.so.8" in body["asr"]["error"]
