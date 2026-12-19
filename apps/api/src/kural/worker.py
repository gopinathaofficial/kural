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
    log.info("render_script", extra={"job_id": render_id, "run_id": script_id})
    settings = get_settings()
    with session_scope() as session:
        script = session.get(ScriptRow, script_id)
        render = session.get(RenderRow, render_id)
        if script is None or render is None:
            return render_id
        reel = dict(script.reel_doc)
        from kural.agents.pipeline import PipelineDeps, _maybe_prebuilt_voice
        from kural.brand.inject import inject_active_brand

        reel = inject_active_brand(session, reel)
        ReelDoc.model_validate(reel)
        deps = PipelineDeps(
            settings=settings,
            session=session,
            checkpointer=None,
            chat=None,
            reasoner=None,
            renderer=HttpRenderer(settings),
        )
        reel = _maybe_prebuilt_voice(deps, reel, render_id)
        script.reel_doc = reel
        session.add(script)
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


# --- ws:E ---
async def generate_pack(
    ctx: dict[str, Any],
    project_id: str,
    formats: list[str],
    job_id: str,
    run_id: str = "",
) -> str:
    from kural.agents.pack.graph import run_pack
    from kural.db.models import Project, ReportRow
    from kural.jobs.service import update_job

    del ctx
    log.info("generate_pack", extra={"job_id": job_id, "run_id": run_id})
    deadline = asyncio.get_running_loop().time() + 50 * 60
    while run_id and asyncio.get_running_loop().time() < deadline:
        with session_scope() as session:
            report = session.get(ReportRow, run_id)
            run = session.get(Run, run_id)
            if report is not None:
                break
            if run is not None and run.status == "failed":
                update_job(session, job_id, status="error", error=run.error or "research failed")
                return job_id
        await asyncio.sleep(3)
    with session_scope() as session:
        update_job(session, job_id, status="running", progress=0.1)
        project = session.get(Project, project_id)
        if project is not None:
            project.status = "generating"
            session.add(project)

    def _run() -> dict[str, Any]:
        with session_scope() as session:
            update_job(session, job_id, progress=0.3)
            result = run_pack(project_id, formats, session)
            update_job(session, job_id, progress=0.9)
            return result

    try:
        result = await asyncio.to_thread(_run)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
            project = session.get(Project, project_id)
            if project is not None:
                project.status = "failed"
                session.add(project)
        raise
    with session_scope() as session:
        update_job(
            session,
            job_id,
            status="done",
            progress=1.0,
            result={"assets": result.get("assets")},
        )
        project = session.get(Project, project_id)
        if project is not None:
            project.status = "ready"
            session.add(project)
    return job_id


async def regenerate_asset(
    ctx: dict[str, Any],
    asset_id: str,
    instruction: str,
    part: int | None,
    job_id: str,
) -> str:
    from kural.agents.pack.graph import run_pack
    from kural.db.models import Asset
    from kural.jobs.service import update_job

    del ctx, instruction, part
    with session_scope() as session:
        update_job(session, job_id, status="running", progress=0.2)
        asset = session.get(Asset, asset_id)
        if asset is None:
            update_job(session, job_id, status="error", error="asset not found")
            return job_id
        project_id = asset.project_id
        kind = asset.kind

    def _run() -> None:
        with session_scope() as session:
            run_pack(project_id, [kind], session)

    try:
        await asyncio.to_thread(_run)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
        raise
    with session_scope() as session:
        update_job(session, job_id, status="done", progress=1.0)
    return job_id


async def render_asset(ctx: dict[str, Any], asset_id: str, job_id: str) -> str:
    from kural.assets.render import render_asset
    from kural.db.models import Asset, RenderRow, ScriptRow
    from kural.jobs.service import update_job

    del ctx
    with session_scope() as session:
        update_job(session, job_id, status="running", progress=0.2)
        asset = session.get(Asset, asset_id)
        if asset is None:
            update_job(session, job_id, status="error", error="asset not found")
            return job_id
        kind = asset.kind
        project_id = asset.project_id
    try:
        if kind == "reel":
            with session_scope() as session:
                run = session.scalars(
                    select(Run).where(Run.project_id == project_id).order_by(Run.created_at.desc())
                ).first()
                script = None
                if run is not None:
                    script = session.scalars(
                        select(ScriptRow)
                        .where(ScriptRow.run_id == run.id)
                        .order_by(ScriptRow.version.desc())
                    ).first()
                if script is None:
                    raise RuntimeError("no reel script to render")
                render_id = script.id[:12] + "r"
                existing = session.get(RenderRow, render_id)
                if existing is None:
                    session.add(RenderRow(id=render_id, script_id=script.id, status="queued"))
                script_id = script.id
            await render_script({}, script_id, render_id)
        else:
            with session_scope() as session:
                asset = session.get(Asset, asset_id)
                if asset is None:
                    raise RuntimeError("asset not found")
                await render_asset(session, asset)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
        raise
    with session_scope() as session:
        update_job(session, job_id, status="done", progress=1.0)
        asset = session.get(Asset, asset_id)
        if asset is not None:
            asset.status = "rendered"
            session.add(asset)
    return job_id


# --- end ws:E ---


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
        generate_pack,
        regenerate_asset,
        render_asset,
        # --- ws:F ---
        analytics_sync_cron,
        inbox_sync_cron,
        weekly_insights_cron,
        instagram_refresh_cron,
        # --- ws:F end ---
    ]
    cron_jobs: ClassVar[list[Any]] = [
        cron(publish_scheduled, second={0, 30}),
        # --- ws:B ---
        cron(radar_scan, hour={0, 6, 12, 18}, minute=5),
        cron(release_watch, minute={0, 30}),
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
