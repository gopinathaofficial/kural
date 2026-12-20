"""Redis pub/sub helpers for run events."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import redis

from kural.config import get_settings

_client: redis.Redis | None = None


def redis_client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


def channel_for(run_id: str) -> str:
    return f"kural:run:{run_id}:events"


def log_key(run_id: str) -> str:
    return f"kural:run:{run_id}:log"


def publish_event(
    run_id: str,
    *,
    type: str,
    node: str | None = None,
    message: str | None = None,
    progress: float | None = None,
    status: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "id": uuid4().hex,
        "ts": datetime.now(UTC).isoformat(),
        "type": type,
        "node": node,
        "message": message,
        "progress": progress,
        "status": status,
    }
    if extra:
        event.update(extra)
    payload = json.dumps(event)
    try:
        client = redis_client()
        client.rpush(log_key(run_id), payload)
        client.ltrim(log_key(run_id), -500, -1)
        client.publish(channel_for(run_id), payload)
    except redis.RedisError:
        logging.getLogger(__name__).warning("Run notification unavailable: %s", run_id)
    return event


def recent_events(run_id: str) -> list[dict[str, Any]]:
    raw = redis_client().lrange(log_key(run_id), 0, -1)
    items = list(raw) if isinstance(raw, list) else []
    events: list[dict[str, Any]] = []
    for item in items:
        try:
            parsed = json.loads(item)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            events.append(parsed)
    return events
