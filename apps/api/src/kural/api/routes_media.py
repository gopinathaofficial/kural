"""Media library: chunked upload, list, detail, tags, clips."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from ulid import ULID

from kural.api.contracts import MediaOut
from kural.config import get_settings
from kural.db.models import Edit, Media, Project
from kural.db.session import session_scope
from kural.edit.build import build_edl
from kural.edit.clipper import find_clips
from kural.edit.schema import EditSettings
from kural.jobs.service import create_job
from kural.media.ingest import media_dir
from kural.media.upload import CHUNK_SIZE, UploadError, assemble, create_upload, write_chunk
from kural.queue import enqueue
from kural.studio_links import attach_media, media_usage, projects_for_media

router = APIRouter(tags=["media"])


class UploadInit(BaseModel):
    filename: str
    size: int
    mime: str = "application/octet-stream"


class MediaPatch(BaseModel):
    tags: list[str] = Field(default_factory=list)


class AttachBody(BaseModel):
    project_id: str


def _payload(row: Media) -> dict[str, Any]:
    return {
        "id": row.id,
        "kind": row.kind,
        "filename": row.filename,
        "path": row.path,
        "size_bytes": row.size_bytes,
        "probe": row.probe,
        "proxy_path": row.proxy_path,
        "transcript": row.transcript,
        "faces_path": row.faces_path,
        "duration_s": row.duration_s,
        "tags": row.tags or [],
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "proxy_url": f"/api/media/{row.id}/file?kind=proxy" if row.proxy_path else None,
        "thumb_url": f"/api/media/{row.id}/file?kind=thumb",
        "project_ids": [],
    }


def _payload_with_usage(session: Any, row: Media) -> dict[str, Any]:
    payload = _payload(row)
    usage = media_usage(session, row.id)
    payload["project_ids"] = [item.id for item in projects_for_media(session, row.id)]
    payload["usage"] = usage
    return payload


def _kind_for(filename: str, mime: str) -> str:
    lower = filename.lower()
    if mime.startswith("audio") or lower.endswith((".wav", ".mp3", ".m4a")):
        return "audio"
    if mime.startswith("image") or lower.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return "image"
    return "video"


@router.post("/media/uploads")
def start_upload(body: UploadInit) -> dict[str, Any]:
    try:
        return create_upload(body.filename, body.size, body.mime)
    except UploadError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.put("/media/uploads/{upload_id}/{index}")
async def put_chunk(upload_id: str, index: int, request: Request) -> dict[str, Any]:
    data = await request.body()
    try:
        return write_chunk(upload_id, index, data)
    except UploadError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.post("/media/uploads/{upload_id}/complete")
async def complete_upload(upload_id: str) -> dict[str, Any]:
    media_id = str(ULID())
    folder = media_dir(media_id)
    try:
        from kural.media.upload import _read_meta

        meta = _read_meta(upload_id)
    except UploadError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    ext = Path(str(meta["filename"])).suffix or ".bin"
    dest = folder / f"original{ext}"
    try:
        assemble(upload_id, dest)
    except UploadError as exc:
        detail: Any = str(exc)
        if exc.missing:
            detail = {"message": str(exc), "missing": exc.missing}
        raise HTTPException(exc.status, detail) from exc
    rel = f"media/{media_id}/original{ext}"
    with session_scope() as session:
        row = Media(
            id=media_id,
            kind=_kind_for(str(meta["filename"]), str(meta.get("mime") or "")),
            filename=str(meta["filename"]),
            path=rel,
            size_bytes=int(meta["size"]),
            tags=[],
        )
        session.add(row)
        job = create_job(session, "media_ingest", {"media_id": media_id})
        job_id = job.id
        session.flush()
        payload = _payload(row)
    try:
        await enqueue("media_ingest", media_id, job_id)
    except Exception:
        from kural.media.ingest import ingest_media

        await ingest_media(media_id, job_id)
    payload["job_id"] = job_id
    payload["chunk_size"] = CHUNK_SIZE
    return payload


@router.get("/media", response_model=list[MediaOut])
def list_media(kind: str | None = None, q: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Media).order_by(Media.created_at.desc())
        if kind:
            stmt = stmt.where(Media.kind == kind)
        rows = list(session.scalars(stmt))
        if q:
            needle = q.strip().lower()
            words = needle.split()
            filtered: list[Media] = []
            for row in rows:
                blob = " ".join(
                    [
                        row.filename or "",
                        " ".join(row.tags or []),
                        json_text(row.transcript),
                    ]
                ).lower()
                if needle in blob:
                    filtered.append(row)
                    continue
                if len(words) >= 3 and row.embedding is not None:
                    filtered.append(row)
            rows = filtered
        return [_payload_with_usage(session, row) for row in rows]


def json_text(transcript: dict[str, object] | None) -> str:
    if not transcript:
        return ""
    parts: list[str] = []
    segments = transcript.get("segments") or []
    if not isinstance(segments, list):
        return ""
    for segment in segments:
        if isinstance(segment, dict):
            parts.append(str(segment.get("text") or ""))
    return " ".join(parts)


@router.get("/media/{media_id}", response_model=MediaOut)
def get_media(media_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        return _payload_with_usage(session, row)


@router.post("/media/{media_id}/attach")
def attach_media_to_project(media_id: str, body: AttachBody) -> dict[str, Any]:
    with session_scope() as session:
        media = session.get(Media, media_id)
        if media is None:
            raise HTTPException(404, "media not found")
        project = session.get(Project, body.project_id)
        if project is None:
            raise HTTPException(404, "project not found")
        ids = attach_media(session, project, media)
        return {
            "media_id": media_id,
            "project_id": project.id,
            "media_ids": ids,
            "status": "attached",
        }


@router.patch("/media/{media_id}")
def patch_media(media_id: str, body: MediaPatch) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        row.tags = list(body.tags)
        session.add(row)
        session.flush()
        return _payload(row)


@router.delete("/media/{media_id}")
def delete_media(media_id: str) -> dict[str, str]:
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        session.delete(row)
    return {"status": "deleted"}


@router.get("/media/{media_id}/file")
def media_file(media_id: str, kind: str = Query(default="proxy")) -> FileResponse:
    settings = get_settings()
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        mapping = {
            "original": row.path,
            "proxy": row.proxy_path or row.path,
            "thumb": f"media/{media_id}/thumb.jpg",
            "audio": f"media/{media_id}/audio.wav",
        }
        rel = mapping.get(kind)
        if not rel:
            raise HTTPException(400, "unknown file kind")
    target = (Path(settings.data_dir) / rel).resolve()
    root = Path(settings.data_dir).resolve()
    if root not in target.parents and target != root:
        raise HTTPException(400, "invalid path")
    if not target.is_file():
        raise HTTPException(404, "file not found")
    media = "video/mp4" if target.suffix == ".mp4" else None
    if target.suffix in {".jpg", ".jpeg"}:
        media = "image/jpeg"
    if target.suffix == ".wav":
        media = "audio/wav"
    if target.suffix == ".png":
        media = "image/png"
    return FileResponse(target, media_type=media)


@router.post("/media/{media_id}/clips")
def media_clips(media_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        transcript = dict(row.transcript or {})
    clips = find_clips(transcript, n=5)
    return {"clips": [clip.model_dump() for clip in clips]}


@router.post("/media/{media_id}/clips/{n}/edit")
def clip_to_edit(media_id: str, n: int) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise HTTPException(404, "media not found")
        transcript = dict(row.transcript or {})
        media = {
            "id": row.id,
            "transcript": transcript,
            "duration_s": row.duration_s,
            "audio_path": str(Path(get_settings().data_dir) / "media" / media_id / "audio.wav"),
        }
    clips = find_clips(transcript, n=max(n + 1, 5))
    if n < 0 or n >= len(clips):
        raise HTTPException(404, "clip not found")
    clip = clips[n]
    edl = build_edl(
        media,
        EditSettings(output="9x16", range_start=clip.start, range_end=clip.end),
        audio_path=Path(str(media["audio_path"])),
    )
    edit_id = str(ULID())
    with session_scope() as session:
        session.add(
            Edit(
                id=edit_id,
                media_id=media_id,
                edl=edl.model_dump(),
                version=1,
                status="draft",
            )
        )
        session.flush()
    return {"id": edit_id, "media_id": media_id, "edl": edl.model_dump(), "clip": clip.model_dump()}
