"""arq worker entrypoint: `arq kural.worker.WorkerSettings`."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, ClassVar

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import select

from kural.agents.pipeline import execute_run
from kural.checkpoint import checkpointer_for
from kural.config import get_settings
from kural.db.models import TERMINAL_STATUSES, RenderRow, Run, ScriptRow
from kural.db.repo import set_status
from kural.db.session import session_scope
from kural.log import configure_logging
from kural.publish.service import publish_due
from kural.reel.schema import ReelDoc
from kural.render.client import HttpRenderer
from kural.render.qa import run_qa

log = logging.getLogger("kural.worker")


async def ping(ctx: dict[str, Any]) -> str:
    return "pong"


async def run_pipeline(ctx: dict[str, Any], run_id: str) -> str:
    settings = get_settings()

    def _run() -> None:
        with checkpointer_for(settings) as saver, session_scope() as session:
            execute_run(run_id, session=session, checkpointer=saver, settings=settings)

    await asyncio.to_thread(_run)
    return run_id


async def resume_pipeline(ctx: dict[str, Any], run_id: str) -> str:
    settings = get_settings()
    with session_scope() as session:
        run = session.get(Run, run_id)
        payload = (
            dict(run.resume_payload or {"action": "approve"}) if run else {"action": "approve"}
        )
        if run is not None:
            run.resume_payload = None
            session.add(run)

    def _run() -> None:
        with checkpointer_for(settings) as saver, session_scope() as session:
            execute_run(
                run_id,
                session=session,
                checkpointer=saver,
                settings=settings,
                resume=payload,
            )

    await asyncio.to_thread(_run)
    return run_id


async def render_script(ctx: dict[str, Any], script_id: str, render_id: str) -> str:
    settings = get_settings()
    with session_scope() as session:
        script = session.get(ScriptRow, script_id)
        render = session.get(RenderRow, render_id)
        if script is None or render is None:
            return render_id
        reel = dict(script.reel_doc)
        ReelDoc.model_validate(reel)
        run = session.get(Run, script.run_id)
        target = 45.0
        if run is not None:
            raw_target = (run.brief or {}).get("target_seconds") or 45
            target = float(raw_target) if isinstance(raw_target, (int, float, str)) else 45.0
            set_status(session, run, "rendering")
    result = await asyncio.to_thread(HttpRenderer(settings).render, render_id, reel)
    with session_scope() as session:
        render = session.get(RenderRow, render_id)
        script = session.get(ScriptRow, script_id)
        if render is None or script is None:
            return render_id
        render.status = result.status
        render.progress = result.progress
        render.mp4_path = result.mp4_path
        render.thumb_path = result.thumb_path
        session.add(render)
        run = session.get(Run, script.run_id)
        if result.status != "done" or not result.mp4_path:
            if run is not None:
                set_status(session, run, "failed", error=result.error or "render failed")
            return render_id
        mp4 = Path(settings.data_dir) / result.mp4_path
        qa = run_qa(mp4, target_seconds=target, timeline_path=mp4.with_name("timeline.json"))
        render.qa = qa
        session.add(render)
        if run is not None:
            set_status(session, run, "awaiting_publish_approval" if qa.get("passed") else "failed")
            if not qa.get("passed"):
                run.error = "QA failed"
    return render_id


async def publish_scheduled(ctx: dict[str, Any]) -> int:
    with session_scope() as session:
        return await publish_due(session)


# --- ws:B ---
async def radar_scan(ctx: dict[str, Any]) -> str:
    del ctx
    settings = get_settings()
    if not settings.radar_enabled:
        return "disabled"
    from kural.radar.scan import scan

    result = await scan()
    return f"ideas:{result.created}"


async def release_watch(ctx: dict[str, Any]) -> str:
    del ctx
    settings = get_settings()
    if not settings.release_watch_enabled:
        return "disabled"
    from kural.radar.releases import watch_releases

    created = await watch_releases()
    return f"releases:{created}"


async def recover_runs(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    with session_scope() as session:
        stmt = select(Run).where(Run.status.notin_(list(TERMINAL_STATUSES)))
        runs = list(session.scalars(stmt))
    redis = ctx["redis"]
    for run in runs:
        if run.status in {"awaiting_script_approval", "awaiting_publish_approval"}:
            continue
        if run.status == "queued":
            await redis.enqueue_job("run_pipeline", run.id)
            continue
        log.info("recovering run", extra={"run_id": run.id, "status": run.status})
        await redis.enqueue_job("run_pipeline", run.id)
    del settings


async def startup(ctx: dict[str, Any]) -> None:
    configure_logging()
    try:
        with checkpointer_for() as saver:
            saver.setup()
    except Exception:
        log.exception("checkpointer setup failed")
    await recover_runs(ctx)


# --- ws:D ---
async def media_ingest(ctx: dict[str, Any], media_id: str, job_id: str) -> str:
    from kural.media.ingest import ingest_media

    del ctx
    await ingest_media(media_id, job_id)
    return media_id


async def footage_render(ctx: dict[str, Any], edit_id: str, job_id: str) -> str:
    from kural.edit.render import render_footage

    del ctx
    await render_footage(edit_id, job_id)
    return edit_id


# --- end ws:D ---


class WorkerSettings:
    functions: ClassVar[list[Any]] = [
        ping,
        run_pipeline,
        resume_pipeline,
        render_script,
        media_ingest,
        footage_render,
        radar_scan,
        release_watch,
    ]
    cron_jobs: ClassVar[list[Any]] = [
        cron(publish_scheduled, second={0, 30}),
        # --- ws:B ---
        cron(radar_scan, hour={0, 6, 12, 18}, minute=5),
        cron(release_watch, minute={0, 30}),
    ]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    health_check_interval = 30
    max_jobs = 4
    job_timeout = 3600
