"""GPU client stub. Workstream C fills the typed engine methods."""

from __future__ import annotations

from typing import Any

import httpx

from kural.config import get_settings


class GpuClient:
    """HTTP client for gpu-worker. S0 only implements health; later workstreams add engines."""

    def __init__(self, base_url: str | None = None, timeout_s: float = 600.0) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.gpu_url).rstrip("/")
        self.timeout_s = timeout_s
        self.fake = settings.fake_gpu

    async def health(self) -> dict[str, Any]:
        if self.fake:
            return {
                "status": "ok",
                "cuda": True,
                "device": "fake",
                "vram_total_mb": 12288,
            }
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.get(f"{self.base_url}/health")
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}

    async def status(self) -> dict[str, Any]:
        if self.fake:
            return {"loaded": None, "queue": []}
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.get(f"{self.base_url}/status")
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}
