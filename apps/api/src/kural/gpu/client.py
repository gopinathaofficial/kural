"""GPU client stub. Workstream C fills the typed engine methods."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from kural.config import get_settings

WORDS_PER_SECOND = 2.6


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

    # --- ws:D ---
    def _data_path(self, path: str) -> Path:
        candidate = Path(path)
        if candidate.is_file():
            return candidate
        return Path(get_settings().data_dir) / path

    def _rel(self, path: Path) -> str:
        root = Path(get_settings().data_dir).resolve()
        try:
            return str(path.resolve().relative_to(root))
        except ValueError:
            return str(path)

    async def transcribe(self, path: str, language: str | None = "en") -> dict:  # type: ignore[type-arg]
        if self.fake:
            return _fake_transcript(self._data_path(path), language)
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(
                f"{self.base_url}/asr/transcribe",
                json={"path": path, "language": language, "word_timestamps": True},
            )
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}

    async def align(self, path: str, text: str) -> dict:  # type: ignore[type-arg]
        if self.fake:
            return _fake_align(text)
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(
                f"{self.base_url}/asr/align",
                json={"path": path, "text": text},
            )
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}

    async def faces(self, video_path: str, sample_fps: int = 5) -> dict:  # type: ignore[type-arg]
        if self.fake:
            return _fake_faces(self._data_path(video_path), sample_fps, self._rel)
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(
                f"{self.base_url}/vision/faces",
                json={"video_path": video_path, "sample_fps": sample_fps},
            )
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}

    # --- end ws:D ---


def _fake_transcript(path: Path, language: str | None) -> dict[str, Any]:
    sidecar = path.with_name("transcript.json")
    fixture = (
        Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "footage" / "transcript.json"
    )
    for candidate in (sidecar, fixture):
        if candidate.is_file():
            payload = json.loads(candidate.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload.setdefault("language", language or "en")
                return payload
    text = "This is a fake transcript for the uploaded clip."
    words = _timed_words(text, 0.0)
    return {
        "language": language or "en",
        "segments": [
            {
                "start": words[0]["start"],
                "end": words[-1]["end"],
                "text": text,
                "words": words,
            }
        ],
    }


def _fake_align(text: str) -> dict[str, Any]:
    return {"words": _timed_words(text, 0.0)}


def _timed_words(text: str, start: float) -> list[dict[str, Any]]:
    tokens = [token for token in text.split() if token]
    step = 1.0 / WORDS_PER_SECOND
    words: list[dict[str, Any]] = []
    t = start
    for token in tokens:
        words.append(
            {
                "w": token,
                "start": round(t, 3),
                "end": round(t + step * 0.9, 3),
                "score": 0.99,
            }
        )
        t += step
    return words


def _fake_faces(video_path: Path, sample_fps: int, rel: Any) -> dict[str, Any]:
    duration = 8.0
    try:
        import subprocess

        raw = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(video_path),
            ],
            text=True,
        )
        duration = float(raw.strip() or 8.0)
    except Exception:
        duration = 8.0
    samples: list[dict[str, Any]] = []
    t = 0.0
    step = 1.0 / max(sample_fps, 1)
    while t <= duration + 1e-6:
        samples.append(
            {
                "t": round(t, 3),
                "boxes": [{"x": 0.52, "y": 0.22, "w": 0.20, "h": 0.36, "score": 0.95}],
            }
        )
        t += step
    dest = video_path.with_name("faces.json")
    dest.write_text(json.dumps(samples), encoding="utf-8")
    return {"faces_path": rel(dest), "faces": samples}
