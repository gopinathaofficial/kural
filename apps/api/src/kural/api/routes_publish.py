"""Publish a render and stream job files."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kural.api.serialize import post_payload
from kural.config import get_settings
from kural.db.models import RenderRow
from kural.db.session import session_scope
from kural.publish.service import publish_render

router = APIRouter(tags=["publish"])


class PublishBody(BaseModel):
    platforms: list[str] = Field(default_factory=lambda: ["youtube", "instagram"])
    scheduled_at: datetime | None = None
    captions: dict[str, Any] | None = None


@router.post("/renders/{render_id}/publish")
async def publish(render_id: str, body: PublishBody) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        render = session.get(RenderRow, render_id)
        if render is None:
            raise HTTPException(404, "render not found")
        try:
            posts = await publish_render(
                session,
                render,
                body.platforms,
                captions=body.captions,
                scheduled_at=body.scheduled_at,
                settings=settings,
            )
        except RuntimeError as exc:
            raise HTTPException(400, str(exc)) from exc
        payload = [post_payload(row) for row in posts]
    dry = settings.publish_dry_run
    return {
        "dry_run": dry,
        "posts": payload,
        "message": "Dry-run publish succeeded" if dry else "Publish submitted",
    }


@router.get("/files/{path:path}")
def get_file(path: str) -> FileResponse:
    settings = get_settings()
    root = Path(settings.data_dir).resolve()
    target = (root / path).resolve()
    if root not in target.parents and target != root:
        raise HTTPException(400, "invalid path")
    if not target.is_file():
        raise HTTPException(404, "file not found")
    media = "video/mp4" if target.suffix == ".mp4" else None
    if target.suffix == ".png":
        media = "image/png"
    return FileResponse(target, media_type=media)
