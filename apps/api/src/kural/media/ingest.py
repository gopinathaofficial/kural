"""Ingest a uploaded media file: probe, proxy, audio, transcript, faces, thumbnail."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kural.config import get_settings
from kural.db.models import Media
from kural.db.session import session_scope
from kural.gpu.client import GpuClient
from kural.jobs.service import update_job
from kural.media.probe import probe_media, run_ffmpeg


def media_dir(media_id: str) -> Path:
    path = Path(get_settings().data_dir) / "media" / media_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def original_path(row: Media) -> Path:
    return Path(get_settings().data_dir) / row.path


async def ingest_media(media_id: str, job_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise KeyError(media_id)
        src = Path(settings.data_dir) / row.path
        if job_id:
            update_job(session, job_id, status="running", progress=0.05)

    folder = media_dir(media_id)
    probe = probe_media(src)
    proxy = folder / "proxy.mp4"
    audio = folder / "audio.wav"
    thumb = folder / "thumb.jpg"
    transcript_path = folder / "transcript.json"
    faces_path = folder / "faces.json"

    run_ffmpeg(
        [
            "-i",
            str(src),
            "-vf",
            "scale=-2:720",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "26",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(proxy),
        ]
    )
    run_ffmpeg(["-i", str(src), "-ac", "1", "-ar", "16000", str(audio)])
    run_ffmpeg(["-ss", "0.4", "-i", str(proxy), "-frames:v", "1", str(thumb)])

    client = GpuClient()
    transcript = await client.transcribe(_rel(audio), language="en")
    transcript_path.write_text(json.dumps(transcript, indent=2), encoding="utf-8")
    faces = await client.faces(_rel(proxy), sample_fps=5)
    faces_file = Path(settings.data_dir) / str(faces.get("faces_path") or "")
    if faces_file.is_file() and faces_file.resolve() != faces_path.resolve():
        faces_path.write_text(faces_file.read_text(encoding="utf-8"), encoding="utf-8")
    elif not faces_path.is_file():
        payload = faces.get("faces") if isinstance(faces.get("faces"), list) else []
        faces_path.write_text(json.dumps(payload), encoding="utf-8")

    summary = _summary(transcript)
    with session_scope() as session:
        row = session.get(Media, media_id)
        if row is None:
            raise KeyError(media_id)
        row.probe = probe
        row.proxy_path = _rel(proxy)
        row.transcript = transcript
        row.faces_path = _rel(faces_path)
        row.duration_s = float(probe.get("duration") or 0.0)
        session.add(row)
        if job_id:
            update_job(
                session,
                job_id,
                status="done",
                progress=1.0,
                result={"media_id": media_id, "summary": summary},
            )
    return {"media_id": media_id, "probe": probe, "summary": summary}


def _rel(path: Path) -> str:
    root = Path(get_settings().data_dir).resolve()
    try:
        return str(path.resolve().relative_to(root))
    except ValueError:
        return str(path)


def _summary(transcript: dict[str, Any]) -> str:
    parts: list[str] = []
    for segment in transcript.get("segments") or []:
        if isinstance(segment, dict) and segment.get("text"):
            parts.append(str(segment["text"]))
    text = " ".join(parts).strip()
    return text[:400]
