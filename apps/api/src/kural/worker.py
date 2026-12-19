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
    # --- ws:F ---
    with session_scope() as session:
        return await publish_due(session)
    # --- ws:F end ---


async def analytics_sync_cron(ctx: dict[str, Any]) -> int:
    # --- ws:F ---
    from kural.analytics.sync import sync_due

    with session_scope() as session:
        return await sync_due(session)
    # --- ws:F end ---


async def inbox_sync_cron(ctx: dict[str, Any]) -> int:
    # --- ws:F ---
    from kural.inbox.sync import sync_inbox

    with session_scope() as session:
        return await sync_inbox(session)
    # --- ws:F end ---


async def weekly_insights_cron(ctx: dict[str, Any]) -> str:
    # --- ws:F ---
    from kural.analytics.insights import generate_insights

    with session_scope() as session:
        report = generate_insights(session)
        return report.summary
    # --- ws:F end ---


async def instagram_refresh_cron(ctx: dict[str, Any]) -> None:
    # --- ws:F ---
    from kural.publish.accounts import refresh_instagram

    with session_scope() as session:
        await refresh_instagram(session)
    # --- ws:F end ---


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


class WorkerSettings:
    functions: ClassVar[list[Any]] = [
        ping,
        run_pipeline,
        resume_pipeline,
        render_script,
        # --- ws:F ---
        analytics_sync_cron,
        inbox_sync_cron,
        weekly_insights_cron,
        instagram_refresh_cron,
        # --- ws:F end ---
    ]
    cron_jobs: ClassVar[list[Any]] = [
        cron(publish_scheduled, second={0, 30}),
        # --- ws:F ---
        cron(analytics_sync_cron, hour={0, 3, 6, 9, 12, 15, 18, 21}, minute=0),
        cron(inbox_sync_cron, minute={0, 30}),
        cron(weekly_insights_cron, weekday=0, hour=3, minute=30),
        cron(instagram_refresh_cron, hour=4, minute=0),
        # --- ws:F end ---
    ]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    health_check_interval = 30
    max_jobs = 4
    job_timeout = 3600
