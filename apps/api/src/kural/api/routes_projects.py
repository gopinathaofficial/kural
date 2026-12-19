"""Projects, create wizard backend, and pack generation."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from ulid import ULID

from kural.assets.schema import PACK_FORMATS
from kural.db.models import Asset, AssetVersion, Idea, Project, Run
from kural.db.session import session_scope
from kural.events import publish_event
from kural.jobs.service import create_job
from kural.queue import enqueue

router = APIRouter(tags=["projects"])


class SourceIn(BaseModel):
    kind: Literal["topic", "url", "repo", "media"]
    value: str


class CreateProjectBody(BaseModel):
    title: str
    pillar: str | None = None
    idea_id: str | None = None
    source: SourceIn
    formats: list[str] = Field(default_factory=lambda: list(PACK_FORMATS))
    target_seconds: int | None = 45
    auto_pack: bool = True
    audience: str = "intermediate"


class PackBody(BaseModel):
    formats: list[str] = Field(default_factory=lambda: list(PACK_FORMATS))


def _asset_out(session: Any, asset: Asset) -> dict[str, Any]:
    version = session.scalars(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
        )
    ).first()
    thumb = None
    files = list(version.files or []) if version is not None else []
    for item in files:
        if isinstance(item, dict) and str(item.get("path") or "").endswith(".png"):
            thumb = item.get("url")
            break
    return {
        "id": asset.id,
        "project_id": asset.project_id,
        "kind": asset.kind,
        "status": asset.status,
        "current_version": asset.current_version,
        "title": asset.title,
        "thumb_url": thumb,
        "doc": version.doc if version is not None else {},
        "files": files,
    }


def _project_out(session: Any, project: Project) -> dict[str, Any]:
    assets = list(session.scalars(select(Asset).where(Asset.project_id == project.id)))
    run = session.scalars(
        select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc())
    ).first()
    counts: dict[str, int] = {}
    for asset in assets:
        counts[asset.kind] = counts.get(asset.kind, 0) + 1
    return {
        "id": project.id,
        "title": project.title,
        "pillar": project.pillar,
        "idea_id": project.idea_id,
        "status": project.status,
        "brief": project.brief,
        "asset_counts": counts,
        "asset_count": len(assets),
        "run_id": run.id if run is not None else None,
        "run_status": run.status if run is not None else None,
        "created_at": project.created_at.isoformat() if project.created_at else None,
    }


@router.get("/projects")
def list_projects(status: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Project).order_by(Project.created_at.desc())
        if status:
            stmt = stmt.where(Project.status == status)
        return [_project_out(session, project) for project in session.scalars(stmt)]


@router.post("/projects")
async def create_project(body: CreateProjectBody) -> dict[str, str]:
    project_id = str(ULID())
    run_id = uuid.uuid4().hex[:12]
    topic = body.title.strip() or body.source.value.strip()
    brief = {
        "topic": topic,
        "audience": body.audience,
        "angle": "mental model",
        "target_seconds": body.target_seconds or 45,
        "source": body.source.model_dump(),
        "formats": body.formats,
        "auto_pack": body.auto_pack,
        "pillar": body.pillar,
    }
    with session_scope() as session:
        if body.idea_id:
            idea = session.get(Idea, body.idea_id)
            if idea is not None and not body.title.strip():
                topic = idea.title
                brief["topic"] = topic
        session.add(
            Project(
                id=project_id,
                title=topic,
                pillar=body.pillar,
                idea_id=body.idea_id,
                status="researching",
                brief=brief,
            )
        )
        session.add(
            Run(
                id=run_id,
                topic=topic,
                brief=brief,
                status="queued",
                thread_id=run_id,
                auto_approve=True,
                project_id=project_id,
            )
        )
        job = create_job(
            session,
            "pack.generate",
            {"project_id": project_id, "formats": body.formats, "run_id": run_id},
        )
        job_id = job.id
    publish_event(run_id, type="status", node="intake", message="Project queued", status="queued")
    await enqueue("run_pipeline", run_id)
    if body.auto_pack:
        await enqueue("generate_pack", project_id, body.formats, job_id, run_id)
    return {"project_id": project_id, "run_id": run_id}


@router.get("/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        payload = _project_out(session, project)
        run = session.scalars(
            select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc())
        ).first()
        report = None
        if run is not None:
            from kural.db.repo import report_for, run_cost

            report = report_for(session, run.id)
            payload["run"] = {
                "id": run.id,
                "status": run.status,
                "topic": run.topic,
                "cost_usd": run.cost_usd if run.cost_usd else run_cost(session, run.id),
                "error": run.error,
            }
        assets = list(session.scalars(select(Asset).where(Asset.project_id == project.id)))
        payload["report"] = report
        payload["assets"] = [_asset_out(session, asset) for asset in assets]
        return payload


@router.post("/projects/{project_id}/pack")
async def start_pack(project_id: str, body: PackBody) -> dict[str, str]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        job = create_job(
            session,
            "pack.generate",
            {"project_id": project_id, "formats": body.formats},
        )
        job_id = job.id
        run = session.scalars(
            select(Run).where(Run.project_id == project_id).order_by(Run.created_at.desc())
        ).first()
        run_id = run.id if run is not None else ""
    await enqueue("generate_pack", project_id, body.formats, job_id, run_id)
    return {"job_id": job_id}


# silence unused import if linters look at module level helpers
_ = func
