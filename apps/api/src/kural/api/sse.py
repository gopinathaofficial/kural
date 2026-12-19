"""Server-sent events for a run."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

import redis.asyncio as aioredis
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from kural.config import get_settings
from kural.events import channel_for, recent_events

router = APIRouter(tags=["events"])


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str) -> StreamingResponse:
    async def generate() -> AsyncIterator[str]:
        for event in recent_events(run_id):
            yield f"data: {json.dumps(event)}\n\n"
        client = aioredis.Redis.from_url(get_settings().redis_url, decode_responses=True)
        pubsub = client.pubsub()
        await pubsub.subscribe(channel_for(run_id))
        try:
            yield ": connected\n\n"
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=15.0)
                if message and message.get("type") == "message":
                    data = message.get("data")
                    if isinstance(data, str):
                        yield f"data: {data}\n\n"
                else:
                    yield ": keepalive\n\n"
                await asyncio.sleep(0.05)
        finally:
            await pubsub.unsubscribe(channel_for(run_id))
            await pubsub.aclose()
            await client.aclose()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
