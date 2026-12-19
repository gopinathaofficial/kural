"""Idea inbox, Kanban updates, and radar scan endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from kural.db.models import Idea, Project, Run, TrendItem
from kural.db.session import session_scope
from kural.jobs.service import create_job
from kural.queue import enqueue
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


class ProjectBody(BaseModel):
    formats: list[str] | None = None


class ScanBody(BaseModel):
    pillars: list[str] | None = Field(default=None)


@router.get("/ideas")
def get_ideas(status: str | None = None, pillar: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = list_ideas(session, status=status, pillar=pillar)
        rows.sort(
            key=lambda row: (
                STATUS_ORDER.index(row.status) if row.status in STATUS_ORDER else 99,
                row.position,
            )
        )
        return [idea_out(row) for row in rows]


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
        return idea_out(row)


@router.patch("/ideas/{idea_id}")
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
        return idea_out(row)


@router.post("/ideas/{idea_id}/project")
async def start_project(idea_id: str, body: ProjectBody) -> dict[str, str]:
    with session_scope() as session:
        idea = session.get(Idea, idea_id)
        if idea is None:
            raise HTTPException(404, "idea not found")
        project = Project(
            id=new_id(),
            title=idea.title,
            pillar=idea.pillar,
            idea_id=idea.id,
            status="researching",
            brief={"formats": body.formats or ["reel"], "topic": idea.title},
        )
        session.add(project)
        idea.status = "researching"
        run_id = new_id()[:12]
        session.add(
            Run(
                id=run_id,
                topic=idea.title,
                brief={"topic": idea.title, "audience": "intermediate", "angle": "mental model"},
                status="queued",
                thread_id=run_id,
                project_id=project.id,
            )
        )
        formats = body.formats or [
            "reel",
            "carousel",
            "image_post",
            "thread",
            "linkedin",
            "yt_long",
            "blog",
        ]
        project.brief = {**dict(project.brief or {}), "formats": formats, "auto_pack": True}
        job = create_job(
            session,
            "pack.generate",
            {"project_id": project.id, "formats": formats, "run_id": run_id},
        )
        job_id = job.id
        session.flush()
        project_id = project.id
    await enqueue("run_pipeline", run_id)
    await enqueue("generate_pack", project_id, formats, job_id, run_id)
    return {"project_id": project_id, "run_id": run_id, "job_id": job_id}


@router.post("/radar/scan")
async def radar_scan_route(body: ScanBody) -> dict[str, str]:
    with session_scope() as session:
        job = create_job(session, "radar.scan", {"pillars": body.pillars or []})
        job_id = job.id
    result = await scan(body.pillars)
    return {"job_id": job_id, "created": str(result.created)}


@router.get("/radar/items")
def radar_items(limit: int = 100) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(TrendItem).order_by(TrendItem.seen_at.desc()).limit(limit)
        rows = list(session.scalars(stmt))
        return [trend_out(row) for row in rows]
