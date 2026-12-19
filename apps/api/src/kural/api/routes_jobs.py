"""Job list, detail, cancel, ping, and SSE."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as aioredis
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from kural.config import get_settings
from kural.db.session import session_scope
from kural.jobs.repo import get_job, list_jobs
from kural.jobs.service import JOBS_CHANNEL, create_job, job_event, update_job

router = APIRouter(tags=["jobs"])


def _serialize(job: Any) -> dict[str, Any]:
    return {
        "id": job.id,
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "payload": job.payload,
        "result": job.result,
        "error": job.error,
        "parent_id": job.parent_id,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


@router.get("/jobs")
def jobs_list(
    status: str | None = None,
    kind: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = list_jobs(session, status=status, kind=kind, limit=limit)
        return [_serialize(job) for job in rows]


@router.get("/jobs/events")
async def jobs_events() -> StreamingResponse:
    async def generate() -> AsyncIterator[str]:
        client = aioredis.Redis.from_url(get_settings().redis_url, decode_responses=True)
        pubsub = client.pubsub()
        await pubsub.subscribe(JOBS_CHANNEL)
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
            await pubsub.unsubscribe(JOBS_CHANNEL)
            await pubsub.aclose()
            await client.aclose()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/jobs/ping")
def jobs_ping() -> dict[str, Any]:
    with session_scope() as session:
        job = create_job(session, "ping", {"source": "debug"})
        job = update_job(session, job.id, status="running", progress=0.5)
        job = update_job(session, job.id, status="done", progress=1.0, result={"ok": True})
        return job_event(job) | {"payload": job.payload}


@router.get("/jobs/{job_id}")
def jobs_get(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        job = get_job(session, job_id)
        if job is None:
            raise HTTPException(404, "job not found")
        return _serialize(job)


@router.post("/jobs/{job_id}/cancel")
def jobs_cancel(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        job = get_job(session, job_id)
        if job is None:
            raise HTTPException(404, "job not found")
        if job.status in {"done", "error", "cancelled"}:
            return _serialize(job)
        job = update_job(session, job_id, status="cancelled")
        return _serialize(job)
