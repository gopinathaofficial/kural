"""Create and update studio jobs, then publish Redis events."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from redis import RedisError
from sqlalchemy import event, select, update
from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Job, JobEvent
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
        "attempt": job.attempt,
    }


def publish_job_event(job: Job) -> dict[str, Any]:
    payload = job_event(job)
    try:
        redis_client().publish(JOBS_CHANNEL, json.dumps(payload))
    except RedisError:
        logging.getLogger(__name__).warning("Job notification unavailable: %s", job.id)
    return payload


def record_job_event(session: Session, job: Job) -> None:
    session.add(
        JobEvent(job_id=job.id, status=job.status, progress=job.progress, error=job.error)
    )


@event.listens_for(Session, "after_commit")
def _notify(session: Session) -> None:
    if not session.in_nested_transaction():
        for job in session.info.pop("job_events", {}).values():
            publish_job_event(job)


@event.listens_for(Session, "after_rollback")
def _discard(session: Session) -> None:
    if not session.in_nested_transaction():
        session.info.pop("job_events", None)


def claim_job(session: Session, job_id: str, kind: str) -> Job | None:
    """A duplicate or cancelled delivery must not start work."""
    job = session.scalar(
        update(Job)
        .where(Job.id == job_id, Job.kind == kind, Job.status == "queued")
        .values(
            status="running",
            started_at=datetime.now(UTC),
            progress=0.1,
            attempt=Job.attempt + 1,
        )
        .returning(Job)
    )
    if job is not None:
        record_job_event(session, job)
        session.info.setdefault("job_events", {})[job.id] = job
    return job


def create_job(
    session: Session,
    kind: str,
    payload: dict[str, object] | None = None,
    parent_id: str | None = None,
    operation_key: str | None = None,
) -> Job:
    if operation_key:
        existing = session.scalar(select(Job).where(Job.operation_key == operation_key))
        if existing is not None:
            return existing
    job = Job(
        id=_new_id(),
        kind=kind,
        status="queued",
        progress=0.0,
        payload=payload or {},
        parent_id=parent_id,
        operation_key=operation_key,
        attempt=0,
    )
    session.add(job)
    session.flush()
    record_job_event(session, job)
    session.info.setdefault("job_events", {})[job.id] = job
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
        if status == "queued":
            job.started_at = None
            job.finished_at = None
    if progress is not None:
        job.progress = progress
    if result is not None:
        job.result = result
    if error is not None:
        job.error = error
    session.flush()
    record_job_event(session, job)
    session.info.setdefault("job_events", {})[job.id] = job
    return job


def requeue_expired_job(session: Session, job: Job) -> Job:
    job.status = "queued"
    job.started_at = None
    job.finished_at = None
    job.error = None
    job.progress = 0.0
    session.flush()
    record_job_event(session, job)
    session.info.setdefault("job_events", {})[job.id] = job
    return job


def job_history(session: Session, job_id: str, after: int | None = None) -> list[dict[str, Any]]:
    stmt = select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.id.asc())
    if after is not None:
        stmt = stmt.where(JobEvent.id > after)
    return [
        {
            "event_id": row.id,
            "job_id": row.job_id,
            "status": row.status,
            "progress": row.progress,
            "error": row.error,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in session.scalars(stmt)
    ]
