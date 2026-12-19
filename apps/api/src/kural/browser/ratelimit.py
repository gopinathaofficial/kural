"""Redis token bucket for browser page navigations."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from kural.config import get_settings

Clock = Callable[[], float]


class TokenBucket:
    """Capacity N, refill 1 token every 60/N seconds. Clock is injectable."""

    def __init__(
        self,
        capacity: int | None = None,
        *,
        clock: Clock | None = None,
        redis_client: Any | None = None,
        key: str = "browser:pages",
    ) -> None:
        settings = get_settings()
        self.capacity = int(capacity or settings.browser_max_pages_per_min or 20)
        self.clock = clock or time.monotonic
        self.redis = redis_client
        self.key = key
        self._tokens = float(self.capacity)
        self._updated = self.clock()
        self.refill_every = 60.0 / max(1, self.capacity)

    def _now(self) -> float:
        return float(self.clock())

    def _refill_local(self) -> None:
        now = self._now()
        elapsed = max(0.0, now - self._updated)
        gained = elapsed / self.refill_every
        self._tokens = min(float(self.capacity), self._tokens + gained)
        self._updated = now

    def try_acquire(self) -> bool:
        if self.redis is not None:
            return self._try_acquire_redis()
        self._refill_local()
        if self._tokens >= 1.0:
            self._tokens -= 1.0
            return True
        return False

    def wait_time(self) -> float:
        if self.redis is not None:
            self._try_acquire_redis(peek=True)
        else:
            self._refill_local()
        if self._tokens >= 1.0:
            return 0.0
        missing = 1.0 - self._tokens
        return missing * self.refill_every

    async def acquire(self) -> None:
        import asyncio

        while True:
            if self.try_acquire():
                return
            delay = max(0.01, self.wait_time())
            await asyncio.sleep(delay)

    def _try_acquire_redis(self, peek: bool = False) -> bool:
        assert self.redis is not None
        now = time.time()
        raw = self.redis.hgetall(self.key) or {}
        tokens = float(raw.get("tokens", self.capacity))
        updated = float(raw.get("updated", now))
        elapsed = max(0.0, now - updated)
        tokens = min(float(self.capacity), tokens + elapsed / self.refill_every)
        if peek:
            self._tokens = tokens
            return tokens >= 1.0
        if tokens < 1.0:
            self.redis.hset(self.key, mapping={"tokens": tokens, "updated": now})
            self._tokens = tokens
            return False
        tokens -= 1.0
        self.redis.hset(self.key, mapping={"tokens": tokens, "updated": now})
        self._tokens = tokens
        return True


_limiter: TokenBucket | None = None


def get_limiter() -> TokenBucket:
    global _limiter
    if _limiter is None:
        redis_client = None
        try:
            from kural.events import redis_client as rc

            redis_client = rc()
            redis_client.ping()
        except Exception:
            redis_client = None
        _limiter = TokenBucket(redis_client=redis_client)
    return _limiter
