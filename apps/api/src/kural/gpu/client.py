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

    # --- ws:E ---
    async def generate_image(
        self,
        prompt: str,
        *,
        width: int,
        height: int,
        steps: int = 4,
        seed: int | None = None,
        out_path: str,
    ) -> dict[str, Any]:
        if self.fake:
            _write_gradient_png(out_path, width, height)
            return {"out_path": out_path, "ms": 1}
        body: dict[str, Any] = {
            "prompt": prompt,
            "width": width,
            "height": height,
            "steps": steps,
            "out_path": out_path,
        }
        if seed is not None:
            body["seed"] = seed
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(f"{self.base_url}/image/generate", json=body)
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {"out_path": out_path}

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self.fake:
            from kural.kb.embed import keyword_embed

            return [keyword_embed(text) for text in texts]
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(f"{self.base_url}/embed", json={"texts": texts})
            resp.raise_for_status()
            payload = resp.json()
        vectors = payload.get("vectors") if isinstance(payload, dict) else None
        if not isinstance(vectors, list):
            return []
        return [list(map(float, row)) for row in vectors if isinstance(row, list)]

    # --- end ws:E ---


def _write_gradient_png(path: str, width: int, height: int) -> None:
    """Write a deterministic RGB gradient PNG without extra image libraries."""
    import struct
    import zlib
    from pathlib import Path

    width = max(1, width)
    height = max(1, height)
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend((x * 255 // max(1, width - 1), y * 255 // max(1, height - 1), 160))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png)
