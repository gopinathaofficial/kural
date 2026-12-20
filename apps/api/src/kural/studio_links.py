"""Project media attachments and knowledge usage stored on existing JSON fields."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import Asset, AssetVersion, Edit, KbDocument, Media, Project, Run


def attached_media_ids(project: Project) -> list[str]:
    brief = dict(project.brief or {})
    raw = brief.get("attached_media_ids") or []
    if not isinstance(raw, list):
        return []
    return [str(item) for item in raw if item]


def set_attached_media_ids(project: Project, media_ids: list[str]) -> None:
    brief = dict(project.brief or {})
    brief["attached_media_ids"] = media_ids
    project.brief = brief
    project.updated_at = datetime.now(UTC)


def projects_for_media(session: Session, media_id: str) -> list[Project]:
    found: list[Project] = []
    for project in session.scalars(select(Project)):
        if media_id in attached_media_ids(project):
            found.append(project)
    return found


def attach_media(session: Session, project: Project, media: Media) -> list[str]:
    ids = attached_media_ids(project)
    if media.id not in ids:
        ids.append(media.id)
        set_attached_media_ids(project, ids)
        session.add(project)
        session.flush()
    return ids


def detach_media(session: Session, project: Project, media_id: str) -> list[str]:
    ids = [item for item in attached_media_ids(project) if item != media_id]
    set_attached_media_ids(project, ids)
    session.add(project)
    session.flush()
    return ids


def media_usage(session: Session, media_id: str) -> dict[str, Any]:
    projects = [
        {"id": project.id, "title": project.title}
        for project in projects_for_media(session, media_id)
    ]
    edits = [
        {"id": row.id, "asset_id": row.asset_id, "status": row.status}
        for row in session.scalars(select(Edit).where(Edit.media_id == media_id))
    ]
    assets: list[dict[str, Any]] = []
    needle = media_id
    for asset in session.scalars(select(Asset)):
        version = session.scalars(
            select(AssetVersion).where(
                AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
            )
        ).first()
        blob = str(version.doc if version is not None else "")
        files = str(version.files if version is not None else "")
        if needle in blob or needle in files:
            assets.append(
                {
                    "id": asset.id,
                    "project_id": asset.project_id,
                    "title": asset.title,
                    "kind": asset.kind,
                }
            )
    return {"projects": projects, "edits": edits, "assets": assets}


def kb_meta(doc: KbDocument) -> dict[str, Any]:
    return dict(doc.meta or {})


def kb_excluded(doc: KbDocument, project_id: str | None = None) -> bool:
    meta = kb_meta(doc)
    if meta.get("excluded") is True:
        return True
    if project_id:
        raw = meta.get("excluded_project_ids") or []
        if isinstance(raw, list) and project_id in {str(item) for item in raw}:
            return True
    return False


def kb_exclusions(doc: KbDocument) -> dict[str, Any]:
    meta = kb_meta(doc)
    raw = meta.get("excluded_project_ids") or []
    project_ids = [str(item) for item in raw] if isinstance(raw, list) else []
    return {
        "excluded": bool(meta.get("excluded")),
        "excluded_project_ids": project_ids,
    }


def set_kb_exclusion(
    doc: KbDocument, *, excluded: bool, project_id: str | None = None
) -> dict[str, Any]:
    meta = kb_meta(doc)
    if project_id:
        raw = meta.get("excluded_project_ids") or []
        ids = [str(item) for item in raw] if isinstance(raw, list) else []
        if excluded and project_id not in ids:
            ids.append(project_id)
        if not excluded:
            ids = [item for item in ids if item != project_id]
        meta["excluded_project_ids"] = ids
    else:
        meta["excluded"] = excluded
    doc.meta = meta
    return kb_exclusions(doc)


def kb_usage(session: Session, doc: KbDocument) -> list[dict[str, Any]]:
    needles = {doc.id, doc.title, doc.source}
    needles = {item for item in needles if item}
    used: dict[str, dict[str, Any]] = {}
    for project in session.scalars(select(Project)):
        blob = f"{project.title} {project.brief}"
        if any(needle in blob for needle in needles):
            used[project.id] = {"id": project.id, "title": project.title, "via": "brief"}
    for run in session.scalars(select(Run)):
        blob = f"{run.topic} {run.brief}"
        if run.project_id and any(needle in blob for needle in needles):
            owner = session.get(Project, run.project_id)
            used[run.project_id] = {
                "id": run.project_id,
                "title": owner.title if owner is not None else run.topic,
                "via": "research",
            }
    for asset in session.scalars(select(Asset)):
        version = session.scalars(
            select(AssetVersion).where(
                AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
            )
        ).first()
        blob = str(version.doc if version is not None else "")
        if any(needle in blob for needle in needles):
            owner = session.get(Project, asset.project_id)
            used[asset.project_id] = {
                "id": asset.project_id,
                "title": owner.title if owner is not None else asset.title,
                "via": "draft",
            }
    return list(used.values())


def voice_dependents(session: Session, profile_id: str) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for asset in session.scalars(select(Asset)):
        version = session.scalars(
            select(AssetVersion).where(
                AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
            )
        ).first()
        blob = str(version.doc if version is not None else "")
        if profile_id in blob:
            project = session.get(Project, asset.project_id)
            found[asset.project_id] = {
                "project_id": asset.project_id,
                "project_title": project.title if project is not None else asset.title,
                "asset_id": asset.id,
                "asset_title": asset.title,
            }
    for project in session.scalars(select(Project)):
        if profile_id in str(project.brief or {}):
            found.setdefault(
                project.id,
                {
                    "project_id": project.id,
                    "project_title": project.title,
                    "asset_id": None,
                    "asset_title": None,
                },
            )
    return list(found.values())
