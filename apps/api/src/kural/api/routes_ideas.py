"""Idea inbox, Kanban updates, and radar scan endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.api.contracts import CreateProjectOut, IdeaOut, RadarScanOut
from kural.api.project_creation import CreationKey, ProjectBody, submit_project
from kural.db.models import Idea, Project, TrendItem
from kural.db.session import session_scope
from kural.jobs.service import create_job, update_job
from kural.radar.repo import idea_out, list_ideas, new_id, trend_out, utcnow
from kural.radar.scan import scan

router = APIRouter(tags=["ideas"])

STATUS_ORDER = ["new", "shortlisted", "researching", "in_production", "published", "dismissed"]


class IdeaCreate(BaseModel):
    title: str
    summary: str | None = None
    pillar: str | None = None


class IdeaPatch(BaseModel):
    status: str | None = None
    position: int | None = None
    pillar: str | None = None
    title: str | None = None


class ScanBody(BaseModel):
    pillars: list[str] | None = Field(default=None)


def _summaries(session: Session, rows: list[Idea]) -> list[dict[str, Any]]:
    links: dict[str, list[str]] = {row.id: [] for row in rows}
    if links:
        stmt = (select(Project.idea_id, Project.id)
                .where(Project.idea_id.in_(list(links)))
                .order_by(Project.created_at, Project.id))
        for idea_id, project_id in session.execute(stmt):
            if idea_id is not None:
                links[idea_id].append(project_id)
    return [{**idea_out(row), "project_ids": links[row.id]} for row in rows]


@router.get("/ideas", response_model=list[IdeaOut])
def get_ideas(status: str | None = None, pillar: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = list_ideas(session, status=status, pillar=pillar)
        rows.sort(
            key=lambda row: (
                STATUS_ORDER.index(row.status) if row.status in STATUS_ORDER else 99,
                row.position,
            )
        )
        return _summaries(session, rows)


@router.post("/ideas")
def create_idea(body: IdeaCreate) -> dict[str, Any]:
    with session_scope() as session:
        row = Idea(
            id=new_id(),
            title=body.title,
            summary=body.summary or "",
            pillar=body.pillar,
            status="new",
            score={},
            sources=[],
            kind="manual",
            detected_at=utcnow(),
            position=0,
        )
        session.add(row)
        session.flush()
        return {**idea_out(row), "project_ids": []}


@router.patch("/ideas/{idea_id}", response_model=IdeaOut)
def patch_idea(idea_id: str, body: IdeaPatch) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Idea, idea_id)
        if row is None:
            raise HTTPException(404, "idea not found")
        if body.status is not None:
            row.status = body.status
        if body.position is not None:
            row.position = body.position
        if body.pillar is not None:
            row.pillar = body.pillar
        if body.title is not None:
            row.title = body.title
        session.add(row)
        session.flush()
        return _summaries(session, [row])[0]


@router.post("/ideas/{idea_id}/project", response_model=CreateProjectOut)
async def start_project(
    idea_id: str, body: ProjectBody, idempotency_key: CreationKey = None
) -> dict[str, str]:
    if body.idea_id is not None and body.idea_id != idea_id:
        raise HTTPException(409, "Idea ID does not match the request path.")
    return await submit_project(body.model_copy(update={"idea_id": idea_id}), idempotency_key)


@router.post("/radar/scan", response_model=RadarScanOut)
async def radar_scan_route(body: ScanBody) -> dict[str, str]:
    with session_scope() as session:
        job = create_job(session, "radar.scan", {"pillars": body.pillars or []})
        job_id = job.id
    try:
        result = await scan(body.pillars)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc))
        raise
    with session_scope() as session:
        update_job(session, job_id, status="done", progress=1, result={"created": result.created})
    return {"job_id": job_id, "created": str(result.created)}


@router.get("/radar/items")
def radar_items(limit: int = 100) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(TrendItem).order_by(TrendItem.seen_at.desc()).limit(limit)
        rows = list(session.scalars(stmt))
        return [trend_out(row) for row in rows]
