"""Asset detail, versions, regenerate, render, and approve."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from ulid import ULID

from kural.assets.schema import parse_asset_doc
from kural.assets.validate.platform import validate
from kural.db.models import Asset, AssetVersion
from kural.db.session import session_scope
from kural.jobs.service import create_job
from kural.queue import enqueue

router = APIRouter(tags=["assets"])


class VersionBody(BaseModel):
    doc: dict[str, Any]


class RegenBody(BaseModel):
    instruction: str = ""
    part: int | None = None


class IllustrateBody(BaseModel):
    prompt: str
    width: int = 1024
    height: int = 1024
    seed: int | None = None
    slide_index: int | None = None


def _version_out(row: AssetVersion) -> dict[str, Any]:
    return {
        "id": row.id,
        "asset_id": row.asset_id,
        "version": row.version,
        "doc": row.doc,
        "files": row.files,
        "critic": row.critic,
        "validation": row.validation,
        "created_by": row.created_by,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _asset_detail(session: Any, asset: Asset) -> dict[str, Any]:
    versions = list(
        session.scalars(
            select(AssetVersion)
            .where(AssetVersion.asset_id == asset.id)
            .order_by(AssetVersion.version.asc())
        )
    )
    current = next((row for row in versions if row.version == asset.current_version), None)
    return {
        "id": asset.id,
        "project_id": asset.project_id,
        "kind": asset.kind,
        "status": asset.status,
        "current_version": asset.current_version,
        "title": asset.title,
        "doc": current.doc if current is not None else {},
        "files": current.files if current is not None else [],
        "versions": [_version_out(row) for row in versions],
    }


@router.get("/assets")
def list_assets(kind: str | None = None, project_id: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Asset).order_by(Asset.created_at.desc())
        if kind:
            stmt = stmt.where(Asset.kind == kind)
        if project_id:
            stmt = stmt.where(Asset.project_id == project_id)
        return [_asset_detail(session, asset) for asset in session.scalars(stmt)]


@router.get("/assets/{asset_id}")
def get_asset(asset_id: str) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        return _asset_detail(session, asset)


@router.post("/assets/{asset_id}/versions")
def create_version(asset_id: str, body: VersionBody) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        try:
            parsed = parse_asset_doc(asset.kind, body.doc)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        payload = parsed.model_dump()
        violations = validate(asset.kind, payload)
        version_no = int(asset.current_version or 1) + 1
        row = AssetVersion(
            id=str(ULID()),
            asset_id=asset.id,
            version=version_no,
            doc=payload,
            files=[],
            critic=None,
            validation={"violations": [item.model_dump() for item in violations]},
            created_by="user",
        )
        asset.current_version = version_no
        asset.status = "draft"
        session.add(row)
        session.add(asset)
        session.flush()
        return _version_out(row)


@router.post("/assets/{asset_id}/regenerate")
async def regenerate(asset_id: str, body: RegenBody) -> dict[str, str]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        job = create_job(
            session,
            "pack.regenerate",
            {"asset_id": asset_id, "instruction": body.instruction, "part": body.part},
        )
        job_id = job.id
    await enqueue("regenerate_asset", asset_id, body.instruction, body.part, job_id)
    return {"job_id": job_id}


@router.post("/assets/{asset_id}/render")
async def render(asset_id: str) -> dict[str, str]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        job = create_job(session, "asset.render", {"asset_id": asset_id})
        job_id = job.id
        kind = asset.kind
        project_id = asset.project_id
    if kind == "reel":
        await enqueue("render_asset", asset_id, job_id)
    else:
        await enqueue("render_asset", asset_id, job_id)
    del project_id
    return {"job_id": job_id}


@router.post("/assets/{asset_id}/approve")
def approve(asset_id: str) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        asset.status = "approved"
        session.add(asset)
        session.flush()
        return {
            "id": asset.id,
            "project_id": asset.project_id,
            "kind": asset.kind,
            "status": asset.status,
            "current_version": asset.current_version,
            "title": asset.title,
        }


@router.post("/assets/{asset_id}/illustrate")
async def illustrate(asset_id: str, body: IllustrateBody) -> dict[str, Any]:
    from kural.assets.render import generate_illustration

    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
    result = await generate_illustration(
        body.prompt, width=body.width, height=body.height, seed=body.seed
    )
    if body.slide_index is not None:
        with session_scope() as session:
            asset = session.get(Asset, asset_id)
            if asset is None:
                raise HTTPException(404, "asset not found")
            version = session.scalars(
                select(AssetVersion).where(
                    AssetVersion.asset_id == asset.id,
                    AssetVersion.version == asset.current_version,
                )
            ).first()
            if version is not None:
                doc = dict(version.doc or {})
                slides = doc.get("slides")
                if isinstance(slides, list) and 0 <= body.slide_index < len(slides):
                    slide = dict(slides[body.slide_index])
                    slide["image_path"] = result.get("path")
                    slides[body.slide_index] = slide
                    doc["slides"] = slides
                    version.doc = doc
                    session.add(version)
    return result
