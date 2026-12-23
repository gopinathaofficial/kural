"""Typed HTTP client for gpu-worker, with deterministic fakes when KURAL_FAKE_GPU=1."""

from __future__ import annotations

import hashlib
import json
import math
import struct
import wave
from pathlib import Path
from typing import Any

import httpx

from kural.config import get_settings
from kural.telemetry import span

WORDS_PER_SECOND = 2.6


class GpuClient:
    """HTTP client for gpu-worker. Fake mode never talks to the worker."""

    def __init__(self, base_url: str | None = None, timeout_s: float = 600.0) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.gpu_url).rstrip("/")
        self.timeout_s = timeout_s
        self.fake = settings.fake_gpu

    def _data_path(self, path: str) -> Path:
        candidate = Path(path)
        if candidate.is_file() or candidate.is_absolute():
            return candidate
        return Path(get_settings().data_dir) / path

    def _rel(self, path: Path) -> str:
        root = Path(get_settings().data_dir).resolve()
        try:
            return str(path.resolve().relative_to(root))
        except ValueError:
            return str(path)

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
            return {
                "engines": [],
                "gpu": {"used_mb": 0, "total_mb": 12288},
                "queue": [],
                "loaded": None,
            }
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.get(f"{self.base_url}/status")
            resp.raise_for_status()
            payload = resp.json()
        return payload if isinstance(payload, dict) else {}

    async def _post(self, path: str, body: dict[str, Any], timeout_s: float | None = None) -> dict[str, Any]:  # noqa: E501
        job_id = self._start(path)
        try:
            with span("tool", f"gpu {path.strip('/')}", input=body):
                async with httpx.AsyncClient(timeout=timeout_s or self.timeout_s) as client:
                    resp = await client.post(f"{self.base_url}{path}", json=body)
                    resp.raise_for_status()
                    payload = resp.json()
        except Exception as exc:
            self._finish(job_id, "error", error=str(exc) or type(exc).__name__)
            raise
        result = payload if isinstance(payload, dict) else {}
        self._finish(job_id, "done", {k: v for k, v in result.items() if k != "vectors"})
        return result

    def _start(self, endpoint: str) -> str | None:
        """One job per call, so the activity list shows it once and it always ends."""
        try:
            from kural.db.session import session_scope
            from kural.jobs.service import create_job, update_job

            kind = f"gpu.{endpoint.strip('/').replace('/', '.')}"
            with session_scope() as session:
                job = create_job(session, kind, {"endpoint": endpoint})
                update_job(session, job.id, status="running", progress=0.1)
                return job.id
        except Exception:
            return None

    def _finish(
        self,
        job_id: str | None,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        if job_id is None:
            return
        try:
            from kural.db.session import session_scope
            from kural.jobs.service import update_job

            with session_scope() as session:
                update_job(session, job_id, status=status, progress=1.0, result=result,
                           error=error)
        except Exception:
            return

    async def enroll(self, profile_id: str, samples: list[dict[str, str]]) -> dict[str, Any]:
        if self.fake:
            embeddings = {
                sample["path"]: _fake_embedding(sample["path"], 192) for sample in samples
            }
            return {"ok": True, "embeddings": embeddings}
        return await self._post("/voice/enroll", {"profile_id": profile_id, "samples": samples})

    async def synthesize(
        self,
        profile: dict[str, Any],
        segments: list[dict[str, Any]],
        out_dir: str,
        priority: int = 2,
    ) -> dict[str, Any]:
        if self.fake:
            dest = self._data_path(out_dir)
            dest.mkdir(parents=True, exist_ok=True)
            files: list[dict[str, Any]] = []
            for index, segment in enumerate(segments):
                text = str(segment.get("text") or "")
                words = max(1, len(text.split()))
                duration = words / WORDS_PER_SECOND
                path = dest / f"seg-{index:03d}.wav"
                _write_sine_wav(path, duration)
                files.append({"path": str(path), "duration_s": duration})
            return {"files": files, "sample_rate": 44100}
        return await self._post(
            "/voice/synthesize",
            {
                "profile": profile,
                "segments": segments,
                "out_dir": out_dir,
                "priority": priority,
            },
        )

    async def denoise(self, in_path: str, out_path: str) -> dict[str, Any]:
        if self.fake:
            src = self._data_path(in_path)
            dest = self._data_path(out_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(src.read_bytes() if src.is_file() else b"")
            return {"out_path": str(dest), "snr_before": 18.0, "snr_after": 28.0}
        return await self._post("/audio/denoise", {"in_path": in_path, "out_path": out_path})

    async def similarity(self, a_path: str, b_paths: list[str]) -> dict[str, Any]:
        if self.fake:
            return {"scores": [0.92 for _ in b_paths]}
        return await self._post("/speaker/similarity", {"a_path": a_path, "b_paths": b_paths})

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self.fake:
            return [_fake_embedding(text, 384) for text in texts]
        payload = await self._post("/embed", {"texts": texts})
        vectors = payload.get("vectors")
        if not isinstance(vectors, list):
            return []
        return [list(map(float, row)) for row in vectors if isinstance(row, list)]

    # D/E-compatible methods so S7 can merge without signature churn.
    async def transcribe(self, path: str, language: str | None = "en") -> dict[str, Any]:
        if self.fake:
            return _fake_transcript(self._data_path(path), language)
        return await self._post(
            "/asr/transcribe",
            {"path": path, "language": language, "word_timestamps": True},
        )

    async def align(self, path: str, text: str) -> dict[str, Any]:
        if self.fake:
            return _fake_align(text)
        return await self._post("/asr/align", {"path": path, "text": text})

    async def faces(self, video_path: str, sample_fps: int = 5) -> dict[str, Any]:
        if self.fake:
            return _fake_faces(self._data_path(video_path), sample_fps)
        return await self._post(
            "/vision/faces", {"video_path": video_path, "sample_fps": sample_fps}
        )

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int,
        height: int,
        steps: int = 4,
        seed: int | None = None,
        style: str | None = None,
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
        if style:
            body["style"] = style
        return await self._post("/image/generate", body)

    async def depth_map(self, *, path: str, out_path: str) -> dict[str, Any]:
        if self.fake:
            _write_gradient_png(out_path, 256, 256)
            return {"out_path": out_path, "ms": 1}
        return await self._post("/image/depth", {"path": path, "out_path": out_path})

    async def matte(self, *, path: str, out_path: str) -> dict[str, Any]:
        if self.fake:
            _write_gradient_png(out_path, 256, 256)
            return {"out_path": out_path, "ms": 1}
        return await self._post("/image/matte", {"path": path, "out_path": out_path})

    async def generate_video(
        self,
        *,
        engine: str,
        prompt: str,
        image_path: str,
        out_path: str,
        seed: int | None = None,
        seconds: float = 5.0,
    ) -> dict[str, Any]:
        if self.fake:
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_bytes(b"fake-video")  # noqa: ASYNC240
            return {"out_path": out_path, "ms": 1, "engine": engine}
        body: dict[str, Any] = {
            "engine": engine,
            "prompt": prompt,
            "image_path": image_path,
            "out_path": out_path,
            "seconds": seconds,
        }
        if seed is not None:
            body["seed"] = seed
        return await self._post("/video/generate", body, timeout_s=2700.0)


def _fake_embedding(text: str, dim: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    seed = digest
    while len(values) < dim:
        seed = hashlib.sha256(seed).digest()
        for i in range(0, len(seed), 4):
            raw = int.from_bytes(seed[i : i + 4], "little")
            values.append((raw / 0xFFFFFFFF) * 2.0 - 1.0)
            if len(values) >= dim:
                break
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def _write_sine_wav(path: Path, duration_s: float, sample_rate: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = max(1, int(duration_s * sample_rate))
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n):
            t = i / sample_rate
            sample = 0.2 * math.sin(2 * math.pi * 220 * t) + 0.02 * math.sin(2 * math.pi * 880 * t)
            frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767)))
        handle.writeframes(bytes(frames))


def _timed_words(text: str, start: float) -> list[dict[str, Any]]:
    tokens = [tok for tok in text.split() if tok]
    if not tokens:
        tokens = ["fake"]
    step = 1.0 / WORDS_PER_SECOND
    words: list[dict[str, Any]] = []
    cursor = start
    for token in tokens:
        words.append(
            {
                "w": token,
                "word": token,
                "start": cursor,
                "end": cursor + step,
                "score": 1.0,
            }
        )
        cursor += step
    return words


def _fake_transcript(path: Path, language: str | None) -> dict[str, Any]:
    sidecar = path.with_name("transcript.json")
    fixture = (
        Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "footage" / "transcript.json"
    )
    candidates = [sidecar]
    if path.name in {"audio.wav", "talking_fixture.mp4"} or "media" in path.parts:
        candidates.append(fixture)
    for candidate in candidates:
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
    words = _timed_words(text, 0.0)
    return {"words": [{"w": w["w"], "start": w["start"], "end": w["end"]} for w in words]}


def _fake_faces(video_path: Path, sample_fps: int) -> dict[str, Any]:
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
    faces_path = video_path.with_name("faces.json")
    faces_path.write_text(json.dumps(samples), encoding="utf-8")
    root = Path(get_settings().data_dir).resolve()
    try:
        rel = str(faces_path.resolve().relative_to(root))
    except ValueError:
        rel = str(faces_path)
    return {"faces_path": rel, "faces": samples, "sample_fps": sample_fps}


def _write_gradient_png(path: str, width: int, height: int) -> None:
    import zlib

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
    if not target.is_absolute():
        target = Path(get_settings().data_dir) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png)
