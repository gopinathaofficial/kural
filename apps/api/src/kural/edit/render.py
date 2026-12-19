"""Call the renderer footage endpoint and persist the output."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from kural.config import get_settings
from kural.db.models import Edit, Media
from kural.db.session import session_scope
from kural.edit.schema import Edl
from kural.edit.timeline import remap_words
from kural.jobs.service import update_job
from kural.render.qa import run_qa


async def render_footage(edit_id: str, job_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is None:
            raise KeyError(edit_id)
        media = session.get(Media, row.media_id)
        if media is None:
            raise KeyError(row.media_id)
        version = int(row.version or 1)
        edl = Edl.model_validate(row.edl)
        src = str(Path(settings.data_dir) / media.path)
        crop = row.crop_plan or {}
        if job_id:
            update_job(session, job_id, status="running", progress=0.1)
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
    with session_scope() as session:
        row = session.get(Edit, edit_id)
        if row is not None:
            row.status = "done" if status == "done" and output.is_file() else "error"
            row.output_path = f"edits/{edit_id}/v{version}/output.mp4" if output.is_file() else None
            session.add(row)
        if job_id:
            update_job(
                session,
                job_id,
                status="done" if status == "done" else "error",
                progress=1.0 if status == "done" else 0.0,
                result={"edit_id": edit_id, "qa": qa, "output": str(output)},
                error=None if status == "done" else str(payload.get("error") or "render failed"),
            )
    return {"edit_id": edit_id, "status": status, "qa": qa}
