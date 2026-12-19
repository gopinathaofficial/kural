"""Create and update studio jobs, then publish Redis events."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Job
from kural.events import redis_client

JOBS_CHANNEL = "jobs"


def _new_id() -> str:
    return str(ULID())


def job_event(job: Job) -> dict[str, Any]:
    return {
        "id": job.id,
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "error": job.error,
    }


def publish_job_event(job: Job) -> dict[str, Any]:
    payload = job_event(job)
    redis_client().publish(JOBS_CHANNEL, json.dumps(payload))
    return payload


def create_job(
    session: Session,
    kind: str,
    payload: dict[str, object] | None = None,
    parent_id: str | None = None,
) -> Job:
    job = Job(
        id=_new_id(),
        kind=kind,
        status="queued",
        progress=0.0,
        payload=payload or {},
        parent_id=parent_id,
    )
    session.add(job)
    session.flush()
    publish_job_event(job)
    return job


def update_job(
    session: Session,
    job_id: str,
    *,
    status: str | None = None,
    progress: float | None = None,
    result: dict[str, object] | None = None,
    error: str | None = None,
) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise KeyError(job_id)
    now = datetime.now(UTC)
    if status is not None:
        job.status = status
        if status == "running" and job.started_at is None:
            job.started_at = now
        if status in {"done", "error", "cancelled"}:
            job.finished_at = now
    if progress is not None:
        job.progress = progress
    if result is not None:
        job.result = result
    if error is not None:
        job.error = error
    session.flush()
    publish_job_event(job)
    return job
