import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

import httpx
import psycopg
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from kural.api.contracts import HealthLiveOut, HealthReadyOut
from kural.config import Settings
from kural.deps import SettingsDep

Check = Callable[[], Awaitable[bool]]

router = APIRouter(tags=["health"])


class GpuDetail(BaseModel):
    cuda: bool | None = None
    device: str | None = None
    vram_total_mb: int | None = None
    status: str | None = None
    asr_ok: bool | None = None
    asr_error: str | None = None


class HealthStatus(BaseModel):
    status: str
    db: bool
    redis: bool
    searxng: bool
    renderer: bool
    gpu: bool
    asr: bool | None = None
    browser: bool
    gpu_detail: GpuDetail | None = None


async def check_db(settings: Settings) -> bool:
    async with await psycopg.AsyncConnection.connect(
        settings.psycopg_dsn, connect_timeout=int(settings.health_timeout_s)
    ) as conn:
        await conn.execute("SELECT 1")
    return True


async def check_redis(settings: Settings) -> bool:
    client = aioredis.Redis.from_url(settings.redis_url, socket_timeout=settings.health_timeout_s)
    try:
        return bool(await client.ping())
    finally:
        await client.aclose()


async def check_http(url: str, timeout_s: float) -> bool:
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        resp = await client.get(url)
    return resp.status_code == 200


async def fetch_gpu_detail(settings: Settings) -> GpuDetail | None:
    try:
        async with httpx.AsyncClient(timeout=max(settings.health_timeout_s, 15.0)) as client:
            resp = await client.get(f"{settings.gpu_url.rstrip('/')}/health")
        if resp.status_code != 200:
            return None
        payload = resp.json()
        if not isinstance(payload, dict):
            return None
        asr = payload.get("asr") if isinstance(payload.get("asr"), dict) else {}
        asr_ok = asr.get("ok") if isinstance(asr.get("ok"), bool) else None
        asr_error = None
        if asr.get("error"):
            asr_error = str(asr.get("error"))
        elif asr.get("detail") and asr_ok is False:
            asr_error = str(asr.get("detail"))
        return GpuDetail(
            cuda=payload.get("cuda") if isinstance(payload.get("cuda"), bool) else None,
            device=str(payload["device"]) if payload.get("device") is not None else None,
            vram_total_mb=int(payload["vram_total_mb"])
            if isinstance(payload.get("vram_total_mb"), int)
            else None,
            status=str(payload["status"]) if payload.get("status") is not None else None,
            asr_ok=asr_ok,
            asr_error=asr_error,
        )
    except Exception:
        return None


def get_health_checks(settings: SettingsDep) -> dict[str, Check]:
    t = settings.health_timeout_s
    return {
        "db": lambda: check_db(settings),
        "redis": lambda: check_redis(settings),
        "searxng": lambda: check_http(f"{settings.searxng_url}/healthz", t),
        "renderer": lambda: check_http(f"{settings.renderer_url}/health", t),
        "gpu": lambda: check_http(f"{settings.gpu_url.rstrip('/')}/health", max(t, 15.0)),
        "browser": lambda: check_http(f"{settings.browser_control_url.rstrip('/')}/health", t),
    }


async def _safe(check: Check, limit_s: float) -> bool:
    try:
        async with asyncio.timeout(limit_s):
            return await check()
    except Exception:
        return False


@router.get("/health", response_model=HealthStatus)
async def health(
    settings: SettingsDep,
    checks: Annotated[dict[str, Check], Depends(get_health_checks)],
) -> HealthStatus:
    names = list(checks)
    results = await asyncio.gather(
        *(_safe(checks[n], settings.health_timeout_s + 1) for n in names)
    )
    flags: dict[str, Any] = dict(zip(names, results, strict=True))
    gpu_detail = await fetch_gpu_detail(settings) if flags.get("gpu") else None
    asr_ok = gpu_detail.asr_ok if gpu_detail is not None else None
    required = ("db", "redis", "searxng", "renderer", "gpu", "browser")
    ok = all(flags.get(name, False) for name in required if name in flags) and all(results)
    if asr_ok is False:
        ok = False
    gpu_present = bool(flags.get("gpu")) and (gpu_detail.cuda is not False if gpu_detail else True)
    return HealthStatus(
        status="ok" if ok else "degraded",
        db=bool(flags.get("db")),
        redis=bool(flags.get("redis")),
        searxng=bool(flags.get("searxng")),
        renderer=bool(flags.get("renderer")),
        gpu=gpu_present,
        asr=asr_ok,
        browser=bool(flags.get("browser")),
        gpu_detail=gpu_detail,
    )


@router.get("/health/live", response_model=HealthLiveOut)
async def live() -> dict[str, str]:
    """Process liveness only (used by the container healthcheck)."""
    return {"status": "ok"}


@router.get("/health/ready", response_model=HealthReadyOut)
async def ready(
    settings: SettingsDep,
    checks: Annotated[dict[str, Check], Depends(get_health_checks)],
) -> dict[str, Any]:
    db_ok = await _safe(checks["db"], settings.health_timeout_s + 1)
    redis_ok = await _safe(checks["redis"], settings.health_timeout_s + 1)
    gpu_ok = await _safe(checks["gpu"], max(settings.health_timeout_s, 15.0) + 1)
    gpu_detail = await fetch_gpu_detail(settings) if gpu_ok else None
    asr_ok = gpu_detail.asr_ok if gpu_detail is not None else None
    gpu_present = gpu_ok and (gpu_detail.cuda is not False if gpu_detail else True)
    cpu_needed = (not gpu_present) or asr_ok is False
    return {
        "status": "ready" if db_ok and redis_ok else "not_ready",
        "db": db_ok,
        "redis": redis_ok,
        "gpu": gpu_present,
        "asr": asr_ok,
        "gpu_required": False,
        "cpu_alternatives": ["kokoro", "ffmpeg"] if cpu_needed else [],
        "publish_dry_run": settings.publish_dry_run,
    }
