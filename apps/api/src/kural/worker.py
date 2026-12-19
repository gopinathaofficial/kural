"""arq worker entrypoint: `arq kural.worker.WorkerSettings`."""

from typing import Any, ClassVar

from arq.connections import RedisSettings

from kural.config import get_settings


async def ping(ctx: dict[str, Any]) -> str:
    return "pong"


class WorkerSettings:
    functions: ClassVar[list[Any]] = [ping]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    # `arq --check` (container healthcheck) needs a fresh health key.
    health_check_interval = 30
    max_jobs = 4
