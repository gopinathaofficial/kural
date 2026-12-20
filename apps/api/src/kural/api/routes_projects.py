"""Projects, create wizard backend, and pack generation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from kural.api.contracts import (
    AttachMediaOut,
    CreateProjectOut,
    DetachMediaOut,
    JobIdOut,
    ProjectDetailOut,
    ProjectMediaOut,
    ProjectOut,
)
from kural.api.project_creation import CreateProjectBody, CreationKey, submit_project
from kural.assets.schema import selected_formats
from kural.db.models import Asset, AssetVersion, Media, Project, Run
from kural.db.repo import report_for, run_cost
from kural.db.session import session_scope
from kural.jobs.service import create_job
from kural.queue import notify_work
from kural.studio_links import attach_media, attached_media_ids, detach_media

router = APIRouter(tags=["projects"])


class PackBody(BaseModel):
    formats: list[str]
    run_id: str | None = None


class AttachMediaBody(BaseModel):
    media_id: str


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
        select(Run)
        .where(Run.project_id == project.id)
        .order_by(Run.created_at.desc(), Run.id.desc())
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
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
        "attached_media_ids": attached_media_ids(project),
    }


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(status: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Project).order_by(Project.created_at.desc())
        if status:
            stmt = stmt.where(Project.status == status)
        return [_project_out(session, project) for project in session.scalars(stmt)]


@router.post("/projects", response_model=CreateProjectOut)
async def create_project(
    body: CreateProjectBody, idempotency_key: CreationKey = None
) -> dict[str, str]:
    result = await submit_project(body, idempotency_key)
    return {"project_id": result["project_id"], "run_id": result["run_id"]}


@router.get("/projects/{project_id}", response_model=ProjectDetailOut)
def get_project(project_id: str) -> dict[str, Any]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        payload = _project_out(session, project)
        run = session.get(Run, payload["run_id"]) if payload["run_id"] else None
        report = None
        if run is not None:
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


@router.post("/projects/{project_id}/pack", response_model=JobIdOut)
async def start_pack(project_id: str, body: PackBody) -> dict[str, str]:
    try:
        formats = selected_formats(body.formats)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with session_scope() as session:
        project = session.get(Project, project_id, with_for_update=True)
        if project is None:
            raise HTTPException(404, "project not found")
        stmt = select(Run).where(Run.project_id == project_id)
        if body.run_id:
            stmt = stmt.where(Run.id == body.run_id)
        runs = session.scalars(stmt.limit(2)).all()
        if len(runs) != 1 or runs[0].status != "done" or not report_for(session, runs[0].id):
            raise HTTPException(409, "Select one completed research run before drafting.")
        if project.status == "generating":
            raise HTTPException(409, "Draft generation is already running.")
        run_id = runs[0].id
        project.status = "generating"
        job = create_job(
            session,
            "pack.generate",
            {"project_id": project_id, "formats": formats, "run_id": run_id, "manual": True},
        )
        job_id = job.id
    await notify_work(job_id, "generate_pack", project_id, formats, job_id, run_id)
    return {"job_id": job_id}


def _media_summary(row: Media) -> dict[str, Any]:
    return {
        "id": row.id,
        "kind": row.kind,
        "filename": row.filename,
        "duration_s": row.duration_s,
        "thumb_url": f"/api/media/{row.id}/file?kind=thumb",
        "proxy_url": f"/api/media/{row.id}/file?kind=proxy" if row.proxy_path else None,
    }


@router.get("/projects/{project_id}/media", response_model=ProjectMediaOut)
def list_project_media(project_id: str) -> dict[str, Any]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        items = []
        for media_id in attached_media_ids(project):
            row = session.get(Media, media_id)
            if row is not None:
                items.append(_media_summary(row))
        return {"project_id": project_id, "media": items, "media_ids": attached_media_ids(project)}


@router.post("/projects/{project_id}/media", response_model=AttachMediaOut)
def attach_project_media(project_id: str, body: AttachMediaBody) -> dict[str, Any]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        media = session.get(Media, body.media_id)
        if media is None:
            raise HTTPException(404, "media not found")
        ids = attach_media(session, project, media)
        return {
            "project_id": project_id,
            "media_id": media.id,
            "media_ids": ids,
            "status": "attached",
        }


@router.delete("/projects/{project_id}/media/{media_id}", response_model=DetachMediaOut)
def detach_project_media(project_id: str, media_id: str) -> dict[str, Any]:
    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        ids = detach_media(session, project, media_id)
        return {
            "project_id": project_id,
            "media_id": media_id,
            "media_ids": ids,
            "status": "detached",
        }
