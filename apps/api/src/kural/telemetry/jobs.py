"""Carry the trace from the request that queued a job into the worker that runs it."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import Any

from redis import RedisError

from kural.telemetry.trace import set_actor, span, traceparent

_KEY = "kural:trace:{}"


async def remember(redis: Any, job_id: str) -> None:
    if parent := traceparent():
        await redis.set(_KEY.format(job_id), parent, ex=7 * 86400)


def traced_job(fn: Callable[..., Any]) -> Callable[..., Any]:
    names = list(inspect.signature(fn).parameters)[1:]

    @functools.wraps(fn)
    async def run(ctx: dict[str, Any], *args: Any) -> Any:
        parent = None
        redis, queue_id = ctx.get("redis"), ctx.get("job_id")
        if redis is not None and queue_id:
            try:
                raw = await redis.get(_KEY.format(queue_id))
                parent = raw.decode() if isinstance(raw, bytes) else raw
            except (RedisError, OSError):
                parent = None
        values = dict(zip(names, args, strict=False))
        set_actor("kural")
        with span("job", fn.__name__, parent=parent, run_id=values.get("run_id"), input=values):
            return await fn(ctx, *args)

    return run
