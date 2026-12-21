"""GPU gateway: health, status, queued engine proxy, and job polling."""

from __future__ import annotations

import json
import subprocess
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from kural_gpu.manager import EngineManager
from kural_gpu.protocol import (
    AlignRequest,
    DepthRequest,
    DenoiseRequest,
    EmbedRequest,
    EnrollRequest,
    FacesRequest,
    GenerateImageRequest,
    MatteRequest,
    SimilarityRequest,
    SynthesizeRequest,
    TranscribeRequest,
    VideoRequest,
)
from kural_gpu.queue import JobQueue

manager = EngineManager()
jobs = JobQueue()

_PROBE = """
import json
try:
    import torch
    cuda = bool(torch.cuda.is_available())
    device = torch.cuda.get_device_name(0) if cuda else ""
    vram = int(torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)) if cuda else 0
except Exception:
    cuda, device, vram = False, "", 0
print(json.dumps({"cuda": cuda, "device": device, "vram_total_mb": vram}))
"""


class AsrHealth(BaseModel):
    ok: bool | None = None
    error: str | None = None
    detail: str | None = None
    running: bool | None = None


class HealthResponse(BaseModel):
    status: str
    cuda: bool
    device: str
    vram_total_mb: int
    asr: AsrHealth | None = None


def _system_python() -> str:
    for candidate in ("/opt/conda/bin/python", "/usr/bin/python3", "python3"):
        try:
            subprocess.check_output(
                [candidate, "-c", "import torch"],
                timeout=10,
                stderr=subprocess.DEVNULL,
            )
            return candidate
        except Exception:
            continue
    return "/opt/conda/bin/python"


def probe_cuda() -> dict[str, Any]:
    try:
        raw = subprocess.check_output(
            [_system_python(), "-c", _PROBE],
            timeout=20,
            stderr=subprocess.DEVNULL,
        )
        payload = json.loads(raw.decode())
        if isinstance(payload, dict):
            return payload
    except Exception:
        pass
    return {"cuda": False, "device": "", "vram_total_mb": 0}


def gpu_memory() -> dict[str, int]:
    try:
        raw = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            timeout=10,
            stderr=subprocess.DEVNULL,
        )
        line = raw.decode().strip().splitlines()[0]
        used, total = [int(float(part.strip())) for part in line.split(",")[:2]]
        return {"used_mb": used, "total_mb": total}
    except Exception:
        probed = probe_cuda()
        return {"used_mb": 0, "total_mb": int(probed.get("vram_total_mb") or 0)}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    jobs.start()
    manager.start_reaper()
    try:
        yield
    finally:
        await jobs.stop()
        await manager.stop_reaper()
        await manager.stop_all()


app = FastAPI(title="Kural GPU", version="0.1.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    probed = probe_cuda()
    cuda = bool(probed.get("cuda"))
    asr = manager.asr_health()
    asr_ok = asr.get("ok")
    status = "ok" if cuda and asr_ok is not False else "degraded"
    return HealthResponse(
        status=status,
        cuda=cuda,
        device=str(probed.get("device") or ""),
        vram_total_mb=int(probed.get("vram_total_mb") or 0),
        asr=AsrHealth(
            ok=asr_ok if isinstance(asr_ok, bool) else None,
            error=str(asr["error"]) if asr.get("error") else None,
            detail=str(asr["detail"]) if asr.get("detail") else None,
            running=bool(asr.get("running")) if asr.get("running") is not None else None,
        ),
    )


@app.get("/status")
def status() -> dict[str, Any]:
    return {
        "engines": manager.status_engines(),
        "gpu": gpu_memory(),
        "queue": jobs.snapshot(),
        "loaded": None,
    }


@app.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict[str, Any]:
    record = jobs.get(job_id)
    if record is None:
        raise HTTPException(404, "job not found")
    return record


async def _enqueue(
    kind: str, priority: int, fn: Callable[[], Awaitable[dict[str, Any]]]
) -> dict[str, Any]:
    try:
        return await jobs.submit(kind, priority, fn)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/voice/enroll")
async def voice_enroll(body: EnrollRequest) -> dict[str, Any]:
    payload = body.model_dump()
    return await _enqueue(
        "voice.enroll", 1, lambda: manager.call("voice", "/voice/enroll", payload)
    )


@app.post("/voice/synthesize")
async def voice_synthesize(body: SynthesizeRequest) -> dict[str, Any]:
    return await _enqueue(
        "voice.synthesize",
        int(body.priority),
        lambda: manager.call("voice", "/voice/synthesize", body.model_dump()),
    )


@app.post("/audio/denoise")
async def audio_denoise(body: DenoiseRequest) -> dict[str, Any]:
    payload = body.model_dump()
    return await _enqueue(
        "audio.denoise", 1, lambda: manager.call("voice", "/audio/denoise", payload)
    )


@app.post("/speaker/similarity")
async def speaker_similarity(body: SimilarityRequest) -> dict[str, Any]:
    return await _enqueue(
        "speaker.similarity",
        1,
        lambda: manager.call("voice", "/speaker/similarity", body.model_dump()),
    )


@app.post("/embed")
async def embed(body: EmbedRequest) -> dict[str, Any]:
    return await _enqueue("embed", 2, lambda: manager.call("embed", "/embed", body.model_dump()))


@app.post("/asr/transcribe")
async def asr_transcribe(body: TranscribeRequest) -> dict[str, Any]:
    return await _enqueue(
        "asr.transcribe",
        1,
        lambda: manager.call("asr", "/asr/transcribe", body.model_dump()),
    )


@app.post("/asr/align")
async def asr_align(body: AlignRequest) -> dict[str, Any]:
    payload = body.model_dump()
    return await _enqueue("asr.align", 1, lambda: manager.call("asr", "/asr/align", payload))


@app.post("/vision/faces")
async def vision_faces(body: FacesRequest) -> dict[str, Any]:
    return await _enqueue(
        "vision.faces",
        2,
        lambda: manager.call("vision", "/vision/faces", body.model_dump()),
    )


@app.post("/image/generate")
async def image_generate(body: GenerateImageRequest) -> dict[str, Any]:
    payload = body.model_dump()
    return await _enqueue(
        "image.generate", 2, lambda: manager.call("image", "/image/generate", payload)
    )


@app.post("/image/depth")
async def image_depth(body: DepthRequest) -> dict[str, Any]:
    return await _enqueue("image.depth", 2, lambda: manager.call("depth", "/image/depth", body.model_dump()))


@app.post("/image/matte")
async def image_matte(body: MatteRequest) -> dict[str, Any]:
    return await _enqueue("image.matte", 2, lambda: manager.call("matte", "/image/matte", body.model_dump()))


@app.post("/video/generate")
async def video_generate(body: VideoRequest) -> dict[str, Any]:
    # Lowest priority: clips take minutes and must never starve voice or captions.
    return await _enqueue("video.generate", 3, lambda: manager.call("video", "/video/generate", body.model_dump(), timeout_s=2400.0))
