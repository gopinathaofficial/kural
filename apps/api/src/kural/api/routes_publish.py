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
from kural.db.models import RenderRow, ScriptRow
from kural.db.session import session_scope
from kural.publish.service import publish_render

router = APIRouter(tags=["publish"])


class PublishBody(BaseModel):
    platforms: list[str] = Field(min_length=1)
    scheduled_at: datetime | None = None
    captions: dict[str, Any] | None = None


@router.post("/renders/{render_id}/publish")
async def publish(render_id: str, body: PublishBody) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        render = session.get(RenderRow, render_id)
        if render is None:
            raise HTTPException(404, "render not found")
        script = session.get(ScriptRow, render.script_id)
        if (not script or render.status != "done" or not script.approved
            or script.reviewed_version != script.version
            or render.reviewed_version != script.version):
            raise HTTPException(409, "Review and render the current script first.")
        if not (settings.publish_dry_run or settings.fake_social):
            raise HTTPException(409, "Live delivery requires a reviewed account and snapshot.")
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
    dry = settings.publish_dry_run or settings.fake_social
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
    if target.suffix == ".wav":
        media = "audio/wav"
    if target.suffix == ".pdf":
        media = "application/pdf"
    if target.suffix in {".txt", ".md"}:
        media = "text/plain; charset=utf-8"
    return FileResponse(target, media_type=media)
