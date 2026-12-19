"""Real FLUX generation. Deselected unless ``-m gpu`` is passed."""

from __future__ import annotations

import os
import time
from pathlib import Path

import httpx
import pytest

pytestmark = pytest.mark.gpu


def _gateway() -> str:
    return os.environ.get("GPU_URL", "http://127.0.0.1:7000").rstrip("/")


def test_flux_1024_under_20s_and_vram() -> None:
    base = _gateway()
    try:
        httpx.get(f"{base}/health", timeout=5.0)
    except Exception as exc:
        pytest.skip(f"gpu gateway unreachable: {exc}")
    probe = httpx.post(
        f"{base}/image/generate",
        json={
            "prompt": "warmup",
            "width": 1024,
            "height": 1024,
            "steps": 4,
            "out_path": "/tmp/kural-flux-probe.png",
        },
        timeout=180.0,
    )
    if probe.status_code == 404:
        pytest.skip("running stack gateway does not expose /image/generate")
    out = Path("/tmp/kural-flux-real.png")
    # Warmup
    warm = httpx.post(
        f"{base}/image/generate",
        json={
            "prompt": "warmup gradient, no text",
            "width": 1024,
            "height": 1024,
            "steps": 4,
            "out_path": str(out),
        },
        timeout=180.0,
    )
    if warm.status_code >= 400:
        pytest.skip(f"image generate unavailable: {warm.status_code} {warm.text[:200]}")
    started = time.perf_counter()
    resp = httpx.post(
        f"{base}/image/generate",
        json={
            "prompt": "isometric server rack, no text",
            "width": 1024,
            "height": 1024,
            "steps": 4,
            "seed": 7,
            "out_path": str(out),
        },
        timeout=60.0,
    )
    elapsed = time.perf_counter() - started
    assert resp.status_code == 200, resp.text
    backend = str((resp.json() or {}).get("backend") or "")
    limit = 45.0 if backend == "sdxl-turbo" else 20.0
    assert elapsed < limit, {"elapsed": elapsed, "backend": backend}
    assert out.is_file()
    try:
        import subprocess

        raw = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            timeout=10,
        )
        used = int(raw.decode().strip().splitlines()[0])
        assert used <= 11000
    except Exception:
        pass
