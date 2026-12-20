"""Asset detail, versions, regenerate, render, and approve."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ulid import ULID

from kural.api.contracts import AssetOut, ExportOut, JobIdOut, VersionOut
from kural.api.project_creation import CreationKey
from kural.assets.schema import RENDERABLE_FORMATS, TEXT_FORMATS, parse_asset_doc
from kural.assets.validate.platform import validate
from kural.reel.schema import require_valid_reel
from kural.db.models import Asset, AssetVersion, Job, Run
from kural.db.session import session_scope
from kural.jobs.service import create_job
from kural.queue import notify_work

router = APIRouter(tags=["assets"])

CONFLICT = {
    "code": "revision_conflict",
    "message": "The draft changed. Reload the saved version and compare.",
    "recovery": ["compare", "keep_working_copy", "reload_after_discard"],
}


class RevisionBody(BaseModel):
    expected_version: int | None = None


class VersionBody(RevisionBody):
    doc: dict[str, Any]


class RegenBody(RevisionBody):
    instruction: str = ""
    part: int | None = None


class RegenDecisionBody(RevisionBody):
    job_id: str


class IllustrateBody(BaseModel):
    prompt: str
    width: int = 1024
    height: int = 1024
    seed: int | None = None
    slide_index: int | None = None


def _conflict(asset: Asset, current: AssetVersion | None) -> HTTPException:
    detail = {
        **CONFLICT,
        "current_version": asset.current_version,
        "saved": _version_out(current) if current is not None else None,
    }
    return HTTPException(409, detail)


def _current_version(session: Session, asset: Asset) -> AssetVersion | None:
    rows = session.scalars(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
        ).limit(2)
    ).all()
    if len(rows) != 1:
        return None
    return rows[0]


def _locked_asset(session: Session, asset_id: str, body: RevisionBody | None) -> Asset:
    asset = session.get(Asset, asset_id, with_for_update=True)
    if asset is None:
        raise HTTPException(404, "asset not found")
    expected = None if body is None else body.expected_version
    if expected is not None and asset.current_version != expected:
        raise _conflict(asset, _current_version(session, asset))
    return asset


def _version_out(row: AssetVersion) -> dict[str, Any]:
    return {
        "id": row.id,
        "asset_id": row.asset_id,
        "version": row.version,
        "doc": row.doc,
        "files": list(row.files or []),
        "critic": row.critic,
        "validation": row.validation,
        "created_by": row.created_by,
        "source_run_id": row.source_run_id,
        "parent_version_id": row.parent_version_id,
        "approved": bool(row.approved),
        "manifest": row.manifest,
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
        "approved": bool(current.approved) if current is not None else False,
        "doc": current.doc if current is not None else {},
        "files": list(current.files or []) if current is not None else [],
        "versions": [_version_out(row) for row in versions],
    }


def _source_run_id(session: Session, asset: Asset) -> str | None:
    run = session.scalars(
        select(Run).where(Run.project_id == asset.project_id).order_by(Run.created_at.desc())
    ).first()
    return run.id if run is not None else None


@router.get("/assets", response_model=list[AssetOut])
def list_assets(kind: str | None = None, project_id: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Asset).order_by(Asset.created_at.desc())
        if kind:
            stmt = stmt.where(Asset.kind == kind)
        if project_id:
            stmt = stmt.where(Asset.project_id == project_id)
        return [_asset_detail(session, asset) for asset in session.scalars(stmt)]


@router.get("/assets/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        return _asset_detail(session, asset)


@router.post("/assets/{asset_id}/versions", response_model=VersionOut)
def create_version(
    asset_id: str, body: VersionBody, idempotency_key: CreationKey = None
) -> dict[str, Any]:
    with session_scope() as session:
        if idempotency_key:
            existing = session.scalar(
                select(AssetVersion).where(AssetVersion.operation_key == idempotency_key)
            )
            if existing is not None:
                if existing.asset_id != asset_id:
                    raise HTTPException(
                        409, "Idempotency-Key is already bound to a different save."
                    )
                return _version_out(existing)
        asset = _locked_asset(session, asset_id, body)
        try:
            parsed = parse_asset_doc(asset.kind, body.doc)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        payload = parsed.model_dump()
        violations = validate(asset.kind, payload)
        current = _current_version(session, asset)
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
            source_run_id=(
                current.source_run_id if current is not None else _source_run_id(session, asset)
            ),
            parent_version_id=current.id if current is not None else None,
            operation_key=idempotency_key,
            approved=False,
        )
        asset.current_version = version_no
        asset.status = "draft"
        session.add(row)
        session.add(asset)
        try:
            session.flush()
        except IntegrityError as exc:
            session.rollback()
            fresh = session.get(Asset, asset_id)
            raise _conflict(fresh or asset, _current_version(session, fresh or asset)) from exc
        return _version_out(row)


@router.post("/assets/{asset_id}/regenerate", response_model=JobIdOut)
async def regenerate(asset_id: str, body: RegenBody) -> dict[str, str]:
    instruction = (body.instruction or "").strip()
    if not instruction:
        raise HTTPException(400, "An instruction is required.")
    with session_scope() as session:
        asset = _locked_asset(session, asset_id, body)
        current = _current_version(session, asset)
        if current is None:
            raise HTTPException(409, "Cannot identify a unique version to regenerate.")
        job = create_job(
            session,
            "pack.regenerate",
            {
                "asset_id": asset_id,
                "instruction": instruction,
                "part": body.part,
                "base_version": asset.current_version,
            },
        )
        job_id = job.id
    await notify_work(job_id, "regenerate_asset", asset_id, instruction, body.part, job_id)
    # Finish the scoped proposal in-process so a missed worker pickup cannot stall review.
    from kural.worker import regenerate_asset

    await regenerate_asset({}, asset_id, instruction, body.part, job_id)
    return {"job_id": job_id}


@router.post("/assets/{asset_id}/regenerate/accept", response_model=VersionOut)
def accept_regenerate(asset_id: str, body: RegenDecisionBody) -> dict[str, Any]:
    from kural.assets.schema import parse_asset_doc
    from kural.assets.validate.platform import validate

    with session_scope() as session:
        asset = _locked_asset(session, asset_id, body)
        job = session.get(Job, body.job_id)
        result = dict(job.result or {}) if job is not None else {}
        if (
            job is None
            or job.kind != "pack.regenerate"
            or job.status != "done"
            or result.get("asset_id") != asset_id
            or result.get("status") != "proposed"
        ):
            raise HTTPException(409, "No regenerate proposal is ready to accept.")
        if int(result.get("base_version") or 0) != asset.current_version:
            raise _conflict(asset, _current_version(session, asset))
        after = result.get("after")
        if not isinstance(after, dict):
            raise HTTPException(409, "The regenerate proposal is missing.")
        try:
            parsed = parse_asset_doc(asset.kind, after)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        payload = parsed.model_dump()
        current = _current_version(session, asset)
        version_no = int(asset.current_version or 1) + 1
        row = AssetVersion(
            id=str(ULID()),
            asset_id=asset.id,
            version=version_no,
            doc=payload,
            files=[],
            critic=None,
            validation={
                "violations": [item.model_dump() for item in validate(asset.kind, payload)]
            },
            created_by="agent",
            source_run_id=(
                current.source_run_id if current is not None else _source_run_id(session, asset)
            ),
            parent_version_id=current.id if current is not None else None,
            approved=False,
        )
        asset.current_version = version_no
        asset.status = "draft"
        session.add(row)
        session.add(asset)
        result["status"] = "accepted"
        result["accepted_version"] = version_no
        job.result = result
        session.add(job)
        session.flush()
        return _version_out(row)


@router.post("/assets/{asset_id}/regenerate/reject", response_model=AssetOut)
def reject_regenerate(asset_id: str, body: RegenDecisionBody) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        job = session.get(Job, body.job_id)
        result = dict(job.result or {}) if job is not None else {}
        if job is None or job.kind != "pack.regenerate" or result.get("asset_id") != asset_id:
            raise HTTPException(404, "Regenerate job not found.")
        result["status"] = "rejected"
        job.result = result
        session.add(job)
        session.flush()
        return _asset_detail(session, asset)


@router.post("/assets/{asset_id}/export", response_model=ExportOut)
async def export_asset(asset_id: str, body: RevisionBody | None = None) -> dict[str, Any]:
    from pathlib import Path

    from kural.assets.export import export_text_revision, require_artifact_files
    from kural.config import get_settings

    with session_scope() as session:
        asset = _locked_asset(session, asset_id, body)
        current = _current_version(session, asset)
        if current is None:
            raise HTTPException(409, "Cannot identify a unique version to export.")
        if not current.approved:
            raise HTTPException(409, "Approve the current asset before exporting.")
        if asset.kind in TEXT_FORMATS:
            try:
                manifest = export_text_revision(session, asset, current)
            except RuntimeError as exc:
                raise HTTPException(409, str(exc)) from exc
            if asset.current_version == current.version:
                asset.status = "approved"
                session.add(asset)
            return {
                "asset_id": asset.id,
                "version": current.version,
                "files": manifest.get("files") or [],
                "manifest": manifest,
            }
        if asset.kind not in RENDERABLE_FORMATS:
            raise HTTPException(409, "This format has no export path.")
        try:
            files = require_artifact_files(current, Path(get_settings().data_dir))
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc
        return {
            "asset_id": asset.id,
            "version": current.version,
            "files": files,
            "manifest": current.manifest,
        }


@router.post("/assets/{asset_id}/render", response_model=JobIdOut)
async def render(
    asset_id: str, body: RevisionBody | None = None, idempotency_key: CreationKey = None
) -> dict[str, str]:
    with session_scope() as session:
        asset = _locked_asset(session, asset_id, body)
        current = _current_version(session, asset)
        if current is None or not current.approved:
            raise HTTPException(409, "Approve the current asset before rendering.")
        if asset.kind == "reel":
            reel = dict(current.doc or {}).get("reel")
            try:
                require_valid_reel(reel if isinstance(reel, dict) else {})
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        if asset.kind in TEXT_FORMATS:
            raise HTTPException(409, "Text drafts skip rendering.")
        if asset.kind not in RENDERABLE_FORMATS:
            raise HTTPException(409, "This format has no version-bound asset renderer.")
        pending = session.scalar(select(Job).where(
            Job.kind == "asset.render", Job.status.in_(("queued", "running")),
            Job.payload["asset_id"].as_string() == asset_id,
            Job.payload["reviewed_version"].as_integer() == current.version,
        ))
        if pending:
            return {"job_id": pending.id}
        job = create_job(
            session,
            "asset.render",
            {
                "asset_id": asset_id,
                "reviewed_version": current.version,
                "asset_version_id": current.id,
            },
            operation_key=idempotency_key,
        )
        job_id = job.id
    await notify_work(job_id, "render_asset", asset_id, job_id)
    return {"job_id": job_id}


@router.post("/assets/{asset_id}/approve", response_model=AssetOut)
def approve(asset_id: str, body: RevisionBody | None = None) -> dict[str, Any]:
    with session_scope() as session:
        asset = _locked_asset(session, asset_id, body)
        current = _current_version(session, asset)
        if current is None:
            raise HTTPException(409, "Cannot identify a unique version for review.")
        if asset.kind == "reel":
            reel = dict(current.doc or {}).get("reel")
            try:
                require_valid_reel(reel if isinstance(reel, dict) else {})
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        current.approved = True
        current.approved_at = datetime.now(UTC)
        asset.status = "approved"
        session.add(current)
        session.add(asset)
        session.flush()
        payload = _asset_detail(session, asset)
        payload["approved"] = True
        return payload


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
                    asset.status = "draft"
                    session.add(version)
    return result
