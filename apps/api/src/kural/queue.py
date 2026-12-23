"""Enqueue arq jobs from the API."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis import RedisError

from kural.config import get_settings
from kural.telemetry.jobs import remember

_pool: ArqRedis | None = None


async def get_pool() -> ArqRedis:
    global _pool
    if _pool is None:
        _pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    return _pool


async def enqueue(name: str, *args: Any) -> None:
    pool = await get_pool()
    job_id = f"{name}:{uuid.uuid4().hex}"
    await remember(pool, job_id)
    await pool.enqueue_job(name, *args, _job_id=job_id)


async def notify_work(
    key: str, name: str, *args: Any, redis: ArqRedis | None = None
) -> None:
    """Rows in SQL are the outbox. Recovery retries any missed notifications."""
    try:
        pool = redis if redis is not None else await get_pool()
        await remember(pool, f"{name}:{key}")
        await pool.enqueue_job(name, *args, _job_id=f"{name}:{key}")
    except (RedisError, OSError):
        logging.getLogger(__name__).warning("Queue unavailable; pending %s:%s", name, key)
