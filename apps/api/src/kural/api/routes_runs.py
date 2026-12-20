"""Run create, list, detail, resume, and SSE."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from kural.api.project_creation import CreationKey, ProjectBody, submit_project
from kural.api.serialize import run_detail, run_summary
from kural.db.models import Run, ScriptRow, SourceRow
from kural.db.repo import get_run, list_runs
from kural.db.session import session_scope
from kural.events import publish_event
from kural.jobs.service import create_job
from kural.queue import notify_work

router = APIRouter(tags=["runs"])


class CreateRunBody(BaseModel):
    topic: str
    audience: str = "intermediate"
    angle: str = "mental model"
    target_seconds: int = Field(default=45, ge=20, le=90)
    auto_approve: bool = False
    formats: list[str] | None = None


class ResumeBody(BaseModel):
    action: Literal["approve"]
    payload: dict[str, Any] | None = None


@router.post("/runs")
async def create_run(body: CreateRunBody, idempotency_key: CreationKey = None) -> dict[str, str]:
    if body.formats is not None:
        result = await submit_project(
            ProjectBody(title=body.topic, audience=body.audience, angle=body.angle,
                        target_seconds=body.target_seconds, formats=body.formats),
            idempotency_key,
        )
        return {"run_id": result["run_id"]}
    run_id = uuid.uuid4().hex[:12]
    brief = {
        "topic": body.topic,
        "audience": body.audience,
        "angle": body.angle,
        "target_seconds": body.target_seconds,
        "auto_approve": False,
    }
    with session_scope() as session:
        job = create_job(session, "run.research", {"run_id": run_id})
        session.add(
            Run(
                id=run_id,
                topic=body.topic,
                brief=brief,
                status="queued",
                thread_id=run_id,
                auto_approve=False,
                research_job_id=job.id,
            )
        )
    publish_event(run_id, type="status", node="intake", message="Run queued", status="queued")
    await notify_work(run_id, "run_pipeline", run_id)
    return {"run_id": run_id}


@router.get("/runs")
def get_runs() -> list[dict[str, Any]]:
    with session_scope() as session:
        return [run_summary(session, run) for run in list_runs(session)]


class ResearchSummary(BaseModel):
    id: str
    project_id: str | None
    topic: str
    created_at: datetime | None
    status: str
    source_types: list[str]


class ResearchPage(BaseModel):
    items: list[ResearchSummary]
    total: int
    page: int
    page_size: int


@router.get("/research/runs")
def research_runs(
    q: str = "", source: str = "", page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    project_id: str | None = None,
    sort: Literal["newest", "oldest"] = "newest",
) -> ResearchPage:
    with session_scope() as session:
        stmt = select(Run.id, Run.project_id, Run.topic, Run.created_at, Run.status)
        if query := q.strip():
            stmt = stmt.where(Run.topic.icontains(query, autoescape=True))
        if kind := source.strip().lower():
            stmt = stmt.where(
                select(SourceRow.id).where(
                    SourceRow.run_id == Run.id, func.lower(SourceRow.source_type) == kind
                ).exists()
            )
        if project_id is not None:
            stmt = stmt.where(Run.project_id == project_id)
        total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        order = ((Run.created_at.asc().nulls_last(), Run.id.asc()) if sort == "oldest"
                 else (Run.created_at.desc().nulls_last(), Run.id.desc()))
        rows = session.execute(
            stmt.order_by(*order)
            .offset((page - 1) * page_size).limit(page_size)
        ).all()
        # Fetch all types on the selected page, not just the type matching the filter.
        types: dict[str, list[str]] = {row.id: [] for row in rows}
        if rows:
            sources = (select(SourceRow.run_id, SourceRow.source_type)
                       .where(SourceRow.run_id.in_(list(types))).distinct()
                       .order_by(SourceRow.source_type))
            for run_id, source_type in session.execute(sources):
                types[run_id].append(source_type)
        return ResearchPage(
            items=[ResearchSummary(**row._mapping, source_types=types[row.id]) for row in rows],
            total=total, page=page, page_size=page_size,
        )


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
        if run.status not in {"awaiting_script_approval", "done", "failed",
                              "awaiting_publish_approval"}:
            raise HTTPException(409, "No script is ready for review.")
        # This legacy action only records script approval. It never resumes a graph,
        # renders, or authorizes publication, even at a saved publication checkpoint.
        payload = body.payload or {}
        stmt = select(ScriptRow).where(ScriptRow.run_id == run_id)
        if "script_id" in payload:
            stmt = stmt.where(ScriptRow.id == payload["script_id"])
        scripts = session.scalars(stmt.limit(2).with_for_update()).all()
        if len(scripts) != 1 or payload.get("version", scripts[0].version) != scripts[0].version:
            raise HTTPException(409, "Select and review the current script version.")
        script = scripts[0]
        script.approved = True
        script.reviewed_version = script.version
        run.resume_payload = None
        if run.status == "awaiting_script_approval":
            run.status = "done"
        return {"status": run.status, "run_id": run_id}
