import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated

import httpx
import psycopg
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from kural.config import Settings
from kural.deps import SettingsDep

Check = Callable[[], Awaitable[bool]]

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: str
    db: bool
    redis: bool
    searxng: bool
    renderer: bool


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


def get_health_checks(settings: SettingsDep) -> dict[str, Check]:
    t = settings.health_timeout_s
    return {
        "db": lambda: check_db(settings),
        "redis": lambda: check_redis(settings),
        "searxng": lambda: check_http(f"{settings.searxng_url}/healthz", t),
        "renderer": lambda: check_http(f"{settings.renderer_url}/health", t),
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
    flags = dict(zip(names, results, strict=True))
    return HealthStatus(status="ok" if all(results) else "degraded", **flags)


@router.get("/health/live")
async def live() -> dict[str, str]:
    """Process liveness only (used by the container healthcheck)."""
    return {"status": "ok"}
