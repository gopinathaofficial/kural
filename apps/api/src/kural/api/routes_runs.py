"""Run create, list, detail, resume, and SSE."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kural.api.serialize import run_detail, run_summary
from kural.db.models import Run
from kural.db.repo import get_run, list_runs
from kural.db.session import session_scope
from kural.events import publish_event
from kural.queue import enqueue

router = APIRouter(tags=["runs"])


class CreateRunBody(BaseModel):
    topic: str
    audience: str = "intermediate"
    angle: str = "mental model"
    target_seconds: int = Field(default=45, ge=20, le=90)
    auto_approve: bool = False


class ResumeBody(BaseModel):
    action: str = "approve"
    payload: dict[str, Any] | None = None


@router.post("/runs")
async def create_run(body: CreateRunBody) -> dict[str, str]:
    run_id = uuid.uuid4().hex[:12]
    brief = {
        "topic": body.topic,
        "audience": body.audience,
        "angle": body.angle,
        "target_seconds": body.target_seconds,
        "auto_approve": body.auto_approve,
    }
    with session_scope() as session:
        session.add(
            Run(
                id=run_id,
                topic=body.topic,
                brief=brief,
                status="queued",
                thread_id=run_id,
                auto_approve=body.auto_approve,
            )
        )
    publish_event(run_id, type="status", node="intake", message="Run queued", status="queued")
    await enqueue("run_pipeline", run_id)
    return {"run_id": run_id}


@router.get("/runs")
def get_runs() -> list[dict[str, Any]]:
    with session_scope() as session:
        return [run_summary(session, run) for run in list_runs(session)]


@router.get("/runs/{run_id}")
def get_run_detail(run_id: str) -> dict[str, Any]:
    with session_scope() as session:
        run = get_run(session, run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        return run_detail(session, run)


@router.post("/runs/{run_id}/resume")
async def resume_run(run_id: str, body: ResumeBody) -> dict[str, str]:
    with session_scope() as session:
        run = get_run(session, run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        run.resume_payload = {"action": body.action, "payload": body.payload}
        session.add(run)
    await enqueue("resume_pipeline", run_id)
    return {"status": "queued", "run_id": run_id}
