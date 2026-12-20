"""Call the renderer footage endpoint and persist the output."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
from ulid import ULID

from kural.config import get_settings
from kural.db.models import Asset, AssetVersion, Edit, Job, Media, Project
from kural.db.session import session_scope
from kural.edit.audio import finish_footage_audio
from kural.edit.schema import Edl
from kural.edit.timeline import remap_words
from kural.jobs.service import claim_job, update_job
from kural.render.qa import run_qa
from kural.studio_links import attached_media_ids


async def render_footage(edit_id: str, job_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        job: Job | None = None
        if job_id:
            job = claim_job(session, job_id, "footage_render")
            if not job:
                return {"edit_id": edit_id, "status": "ignored"}
            if (
                not row
                or job.payload.get("edit_id") != edit_id
                or job.payload.get("reviewed_version") != row.version
            ):
                update_job(session, job_id, status="error", error="Review current edit first.")
                return {"edit_id": edit_id, "status": "error"}
        if row is None:
            raise KeyError(edit_id)
        media = session.get(Media, row.media_id)
        if media is None:
            raise KeyError(row.media_id)
        version = int(row.version or 1)
        edl = Edl.model_validate(row.edl)
        src = str(Path(settings.data_dir) / media.path)
        crop = row.crop_plan or {}
        media_id = media.id
        media_name = media.filename
        project_id = None
        if job is not None:
            raw_project = (job.payload or {}).get("project_id")
            if isinstance(raw_project, str) and raw_project:
                project_id = raw_project
        if project_id is None and row.asset_id:
            asset = session.get(Asset, row.asset_id)
            if asset is not None:
                project_id = asset.project_id
        if project_id is None:
            matches = [
                project.id
                for project in session.query(Project)
                if media_id in attached_media_ids(project)
            ]
            if len(matches) == 1:
                project_id = matches[0]
        row.status = "rendering"
        session.add(row)

    out_dir = Path(settings.data_dir) / "edits" / edit_id / f"v{version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "edl.json").write_text(json.dumps(edl.model_dump(), indent=2), encoding="utf-8")
    job_key = f"{edit_id}-v{version}"
    body = {
        "jobId": job_key,
        "editId": edit_id,
        "version": version,
        "edl": edl.model_dump(),
        "srcPath": src,
        "crop": crop.get("keys") if isinstance(crop, dict) else crop,
        "words": [word.model_dump() for word in remap_words(edl)],
        "brand": {
            "name": settings.brand,
            "handle": settings.handle,
            "mark": "G/",
        },
        "outDir": str(out_dir),
    }
    base = settings.renderer_url.rstrip("/")
    async with httpx.AsyncClient(timeout=1200.0) as client:
        resp = await client.post(f"{base}/render/footage", json=body)
        if resp.status_code not in {200, 202}:
            raise RuntimeError(f"footage render rejected: {resp.status_code} {resp.text}")
        status = "queued"
        payload: dict[str, Any] = {}
        for _ in range(600):
            poll = await client.get(f"{base}/render/{job_key}")
            poll.raise_for_status()
            payload = poll.json()
            status = str(payload.get("status") or "")
            if status in {"done", "error"}:
                break
            import asyncio

            await asyncio.sleep(2.0)
    output = out_dir / "output.mp4"
    renderer_out = Path(settings.data_dir) / "jobs" / job_key / "reel.mp4"
    if not output.is_file() and renderer_out.is_file():
        output.write_bytes(renderer_out.read_bytes())
    audio_finish: dict[str, bool] = {}
    if output.is_file():
        audio_finish = finish_footage_audio(Path(src), output, edl)
    qa: dict[str, Any] = {}
    if output.is_file():
        shorts = edl.output == "9x16"
        qa = run_qa(
            output,
            target_seconds=None,
            timeline_path=out_dir / "timeline.json",
            footage=True,
            output=edl.output,
            shorts=shorts,
        )
    succeeded = status == "done" and output.is_file()
    output_rel = f"edits/{edit_id}/v{version}/output.mp4" if output.is_file() else None
    asset_id = None
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is not None:
            row.status = "done" if succeeded else "error"
            row.output_path = output_rel
            if succeeded and project_id and output_rel:
                asset_id = _link_export(
                    session, row, project_id, media_id, media_name, output_rel, version
                )
            session.add(row)
        if job_id:
            update_job(
                session,
                job_id,
                status="done" if succeeded else "error",
                progress=1.0 if succeeded else 0.0,
                result={
                    "edit_id": edit_id,
                    "audio_finish": audio_finish,
                    "qa": qa,
                    "output": str(output),
                    "output_path": output_rel,
                    "output_url": f"/api/files/{output_rel}" if output_rel else None,
                    "project_id": project_id,
                    "asset_id": asset_id,
                    "version": version,
                },
                error=None if succeeded else str(payload.get("error") or "render failed"),
            )
    return {
        "edit_id": edit_id,
        "status": "done" if succeeded else status,
        "qa": qa,
        "project_id": project_id,
        "asset_id": asset_id,
        "output_path": output_rel,
    }


def _link_export(
    session: Any,
    row: Edit,
    project_id: str,
    media_id: str,
    media_name: str,
    output_rel: str,
    version: int,
) -> str | None:
    project = session.get(Project, project_id)
    if project is None:
        return None
    asset = session.get(Asset, row.asset_id) if row.asset_id else None
    file_entry = {
        "path": output_rel,
        "url": f"/api/files/{output_rel}",
        "kind": "mp4",
        "role": "export",
    }
    doc = {
        "title": media_name,
        "footage": {
            "media_id": media_id,
            "edit_id": row.id,
            "edit_version": version,
            "output_path": output_rel,
        },
    }
    if asset is None:
        asset = Asset(
            id=str(ULID()),
            project_id=project_id,
            kind="reel",
            status="rendered",
            current_version=1,
            title=media_name,
        )
        session.add(asset)
        session.flush()
        session.add(
            AssetVersion(
                id=str(ULID()),
                asset_id=asset.id,
                version=1,
                doc=doc,
                files=[file_entry],
                created_by="export",
                approved=True,
            )
        )
        row.asset_id = asset.id
        return str(asset.id)
    next_version = int(asset.current_version or 1) + 1
    session.add(
        AssetVersion(
            id=str(ULID()),
            asset_id=asset.id,
            version=next_version,
            doc=doc,
            files=[file_entry],
            created_by="export",
            approved=True,
        )
    )
    asset.current_version = next_version
    asset.status = "rendered"
    session.add(asset)
    return str(asset.id)
