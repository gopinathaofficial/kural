"""Auto-edit EDL routes plus editor helpers for scripts, patterns, and timelines."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, cast

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ulid import ULID

from kural.api.serialize import script_payload
from kural.config import get_settings
from kural.db.models import Edit, Media, RenderRow, ScriptRow
from kural.db.session import session_scope
from kural.edit.build import build_edl, build_segments, detect_silences, split_sentences
from kural.edit.reframe import crop_plan
from kural.edit.schema import EditSettings, Edl, Word
from kural.edit.timeline import output_duration, remap_words
from kural.jobs.service import create_job
from kural.queue import enqueue

router = APIRouter(tags=["edits"])


class EditCreate(BaseModel):
    media_id: str
    output: str = "9x16"


class EditPatch(BaseModel):
    words: list[Word] | None = None
    output: str | None = None
    captions: bool | None = None
    caption_style: str | None = None
    intro: bool | None = None
    outro: bool | None = None
    punch_ins: bool | None = None
    music: str | None = None
    overlays: list[dict[str, Any]] | None = None


def _edit_out(row: Edit, media: Media | None = None) -> dict[str, Any]:
    edl = Edl.model_validate(row.edl or {"media_id": row.media_id, "words": [], "segments": []})
    original = float(media.duration_s or 0.0) if media is not None else 0.0
    removed = {"silence": 0, "filler": 0, "retake": 0, "user": 0}
    for word in edl.words:
        if word.removed and word.reason in removed:
            removed[word.reason] += 1
    return {
        "id": row.id,
        "media_id": row.media_id,
        "asset_id": row.asset_id,
        "edl": edl.model_dump(),
        "crop_plan": row.crop_plan,
        "version": row.version,
        "output_path": row.output_path,
        "status": row.status,
        "proxy_url": f"/api/media/{row.media_id}/file?kind=proxy",
        "original_url": f"/api/media/{row.media_id}/file?kind=original",
        "words_out": [word.model_dump() for word in remap_words(edl)],
        "stats": {
            "original_s": original,
            "edited_s": output_duration(edl),
            "removed": removed,
        },
    }


def _media_dict(row: Media) -> dict[str, Any]:
    return {
        "id": row.id,
        "transcript": row.transcript or {},
        "duration_s": row.duration_s,
        "probe": row.probe or {},
        "audio_path": str(Path(get_settings().data_dir) / "media" / row.id / "audio.wav"),
        "faces_path": row.faces_path,
    }


@router.post("/edits")
def create_edit(body: EditCreate) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        media = session.get(Media, body.media_id)
        if media is None:
            raise HTTPException(404, "media not found")
        payload = _media_dict(media)
        faces_path = media.faces_path
        probe = dict(media.probe or {})
        media_row_id = media.id
    output = cast(
        Literal["9x16", "16x9", "1x1"],
        body.output if body.output in {"9x16", "16x9", "1x1"} else "9x16",
    )
    edl = build_edl(
        payload,
        EditSettings(output=output),
        audio_path=Path(str(payload["audio_path"])),
    )
    crop = None
    if faces_path:
        faces_file = Path(settings.data_dir) / faces_path
        if faces_file.is_file():
            faces = json.loads(faces_file.read_text(encoding="utf-8"))
            width = probe.get("width") or 1920
            height = probe.get("height") or 1080
            crop = {
                "keys": crop_plan(
                    faces,
                    int(width) if isinstance(width, (int, float, str)) else 1920,
                    int(height) if isinstance(height, (int, float, str)) else 1080,
                    out=output,
                )
            }
    edit_id = str(ULID())
    with session_scope() as session:
        row = Edit(
            id=edit_id,
            media_id=media_row_id,
            edl=edl.model_dump(),
            crop_plan=crop,
            version=1,
            status="draft",
        )
        session.add(row)
        session.flush()
        media = session.get(Media, media_row_id)
        return _edit_out(row, media)


@router.get("/edits")
def list_edits() -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = list(session.query(Edit).order_by(Edit.created_at.desc()))
        out = []
        for row in rows:
            media = session.get(Media, row.media_id)
            out.append(_edit_out(row, media))
        return out


@router.get("/edits/{edit_id}")
def get_edit(edit_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is None:
            raise HTTPException(404, "edit not found")
        media = session.get(Media, row.media_id)
        return _edit_out(row, media)


@router.patch("/edits/{edit_id}")
def patch_edit(edit_id: str, body: EditPatch) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is None:
            raise HTTPException(404, "edit not found")
        media = session.get(Media, row.media_id)
        edl = Edl.model_validate(row.edl)
        if body.words is not None:
            edl.words = body.words
            audio = Path(settings.data_dir) / "media" / row.media_id / "audio.wav"
            silences = detect_silences(audio if audio.is_file() else None)
            sentences = split_sentences(edl.words)
            edl.segments = build_segments(
                edl.words,
                silences=silences,
                duration=float(media.duration_s or 0) if media else None,
                punch_ins=edl.punch_ins if body.punch_ins is None else body.punch_ins,
                sentences=sentences,
            )
        if body.output in {"9x16", "16x9", "1x1"}:
            edl.output = body.output  # type: ignore[assignment]
        if body.captions is not None:
            edl.captions = body.captions
        if body.caption_style is not None:
            edl.caption_style = body.caption_style
        if body.intro is not None:
            edl.intro = body.intro
        if body.outro is not None:
            edl.outro = body.outro
        if body.punch_ins is not None:
            edl.punch_ins = body.punch_ins
            if not body.punch_ins:
                for segment in edl.segments:
                    segment.zoom = 1.0
        if body.music is not None:
            edl.music = body.music
        if body.overlays is not None and edl.segments:
            from kural.edit.schema import Overlay

            edl.segments[0].overlays = [Overlay.model_validate(item) for item in body.overlays]
        row.edl = edl.model_dump()
        row.version = int(row.version or 1) + 1
        session.add(row)
        session.flush()
        return _edit_out(row, media)


@router.post("/edits/{edit_id}/render")
async def render_edit(edit_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is None:
            raise HTTPException(404, "edit not found")
        row.status = "rendering"
        session.add(row)
        job = create_job(session, "footage_render", {"edit_id": edit_id})
        job_id = job.id
        version = int(row.version or 1)
    try:
        await enqueue("footage_render", edit_id, job_id)
    except Exception:
        from kural.edit.render import render_footage

        await render_footage(edit_id, job_id)
    return {"id": edit_id, "job_id": job_id, "status": "queued", "version": version}


@router.get("/scripts/{script_id}")
def get_script(script_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        payload = script_payload(row)
        renders = (
            session.query(RenderRow)
            .filter(RenderRow.script_id == script_id)
            .order_by(RenderRow.id.desc())
            .all()
        )
        payload["renders"] = [
            {"id": item.id, "status": item.status, "progress": item.progress} for item in renders
        ]
        return payload


@router.get("/renders/{render_id}/timeline")
def get_timeline(render_id: str) -> dict[str, Any]:
    settings = get_settings()
    path = Path(settings.data_dir) / "jobs" / render_id / "timeline.json"
    if not path.is_file():
        raise HTTPException(404, "timeline not found")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise HTTPException(500, "invalid timeline")
    return payload


@router.get("/patterns")
async def list_patterns() -> dict[str, Any]:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{settings.renderer_url.rstrip('/')}/patterns")
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                return payload
    except Exception:
        pass
    return {"patterns": []}
