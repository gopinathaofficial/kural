"""Post designer helpers: list visual assets and pick a thumbnail."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from kural.db.models import Asset, AssetVersion
from kural.db.session import session_scope

router = APIRouter(tags=["posts"])

VISUAL_KINDS = ("carousel", "image_post", "linkedin_doc", "thumbnail")


class PickBody(BaseModel):
    index: int


@router.get("/posts")
def list_posts() -> list[dict[str, Any]]:
    with session_scope() as session:
        assets = list(
            session.scalars(
                select(Asset).where(Asset.kind.in_(VISUAL_KINDS)).order_by(Asset.created_at.desc())
            )
        )
        out: list[dict[str, Any]] = []
        for asset in assets:
            version = session.scalars(
                select(AssetVersion).where(
                    AssetVersion.asset_id == asset.id,
                    AssetVersion.version == asset.current_version,
                )
            ).first()
            out.append(
                {
                    "id": asset.id,
                    "kind": asset.kind,
                    "status": asset.status,
                    "title": asset.title,
                    "project_id": asset.project_id,
                    "doc": version.doc if version is not None else {},
                    "files": version.files if version is not None else [],
                }
            )
        return out


@router.post("/posts/{asset_id}/pick-thumbnail")
def pick_thumbnail(asset_id: str, body: PickBody) -> dict[str, Any]:
    with session_scope() as session:
        asset = session.get(Asset, asset_id)
        if asset is None:
            raise HTTPException(404, "asset not found")
        version = session.scalars(
            select(AssetVersion).where(
                AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
            )
        ).first()
        if version is None:
            raise HTTPException(404, "asset version not found")
        doc = dict(version.doc or {})
        doc["picked"] = body.index
        version.doc = doc
        session.add(version)
        files = list(version.files or [])
        pngs = [
            item
            for item in files
            if isinstance(item, dict) and str(item.get("path") or "").endswith(".png")
        ]
        chosen = pngs[body.index] if 0 <= body.index < len(pngs) else None
        return {"id": asset.id, "picked": body.index, "file": chosen, "doc": doc}
