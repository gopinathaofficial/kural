"""HTTP client for the Remotion renderer service."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from kural.config import Settings, get_settings
from kural.telemetry import traced


@dataclass
class RenderResult:
    job_id: str
    status: str
    progress: float
    mp4_path: str | None
    thumb_path: str | None
    error: str | None = None


class Renderer(Protocol):
    def render(self, job_id: str, doc: dict[str, Any]) -> RenderResult: ...


class HttpRenderer:
    def __init__(self, settings: Settings | None = None, timeout_s: float = 1200.0) -> None:
        self.settings = settings or get_settings()
        self.timeout_s = timeout_s

    @traced("render", "render video", lambda done: {"status": done.status, "file": done.mp4_path})
    def render(self, job_id: str, doc: dict[str, Any]) -> RenderResult:
        base = self.settings.renderer_url.rstrip("/")
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(f"{base}/render", json={"jobId": job_id, "doc": doc})
            if resp.status_code not in {200, 202}:
                raise RuntimeError(f"renderer rejected job: {resp.status_code} {resp.text}")
            deadline = time.monotonic() + self.timeout_s
            while time.monotonic() < deadline:
                poll = client.get(f"{base}/render/{job_id}")
                poll.raise_for_status()
                payload = poll.json()
                status = str(payload.get("status") or "")
                progress = float(payload.get("progress") or 0.0)
                if status == "done":
                    return RenderResult(
                        job_id=job_id,
                        status="done",
                        progress=1.0,
                        mp4_path=f"jobs/{job_id}/reel.mp4",
                        thumb_path=f"jobs/{job_id}/thumb.png",
                    )
                if status == "error":
                    return RenderResult(
                        job_id=job_id,
                        status="error",
                        progress=progress,
                        mp4_path=None,
                        thumb_path=None,
                        error=str(payload.get("error") or "render failed"),
                    )
                time.sleep(2.0)
        raise TimeoutError(f"renderer job {job_id} timed out")


def job_file(data_dir: Path, relative: str) -> Path:
    return Path(data_dir) / relative
