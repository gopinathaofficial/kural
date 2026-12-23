"""arq worker entrypoint: `arq kural.worker.WorkerSettings`."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import select, update

from kural.agents.pipeline import PipelineDeps, PipelineState, _qa, _render, execute_run
from kural.agents.research.state import ResearchReport
from kural.checkpoint import checkpointer_for
from kural.config import get_settings
from kural.db.models import Asset, AssetVersion, Job, Project, RenderRow, Run, ScriptRow
from kural.db.repo import report_for, set_status
from kural.db.session import session_scope
from kural.jobs.service import claim_job, update_job
from kural.log import configure_logging
from kural.queue import notify_work
from kural.render.client import HttpRenderer
from kural.telemetry import configure_tracing
from kural.telemetry.jobs import traced_job

log = logging.getLogger("kural.worker")


async def ping(ctx: dict[str, Any]) -> str:
    return "pong"


async def run_pipeline(ctx: dict[str, Any], run_id: str) -> str:
    settings = get_settings()

    def _run() -> dict[str, Any]:
        with checkpointer_for(settings) as saver, session_scope() as session:
            return execute_run(run_id, session=session, checkpointer=saver, settings=settings)

    result = await asyncio.to_thread(_run)
    if job_id := result.get("pack_job_id"):
        with session_scope() as session:
            job = session.get(Job, job_id)
            if job is None or job.status != "queued":
                return run_id
            payload = job.payload
        await notify_work(job_id, "generate_pack", payload["project_id"], payload["formats"],
                          job_id, run_id, redis=ctx.get("redis"))
    return run_id


async def resume_pipeline(ctx: dict[str, Any], run_id: str) -> str:
    # A pre-upgrade queue item is not evidence of a reviewed version.
    log.warning("Ignoring obsolete resume; review required", extra={"run_id": run_id})
    return run_id


async def render_script(ctx: dict[str, Any], script_id: str, render_id: str) -> str:
    def _run() -> None:
        settings = get_settings()
        with session_scope() as session:
            render = session.scalar(
                update(RenderRow).where(RenderRow.id == render_id,
                    RenderRow.script_id == script_id, RenderRow.status == "queued")
                .values(status="running").returning(RenderRow)
            )
            if render is None:
                return
            script = session.get(ScriptRow, script_id)
            run = session.get(Run, script.run_id) if script else None
            if (not script or not run or not script.approved
                or render.reviewed_version != script.version
                or script.reviewed_version != script.version):
                render.status = "failed"
                if run and run.status == "rendering":
                    set_status(session, run, "awaiting_script_approval")
                return
            deps = PipelineDeps(settings, session, None, None, None, HttpRenderer(settings))
            state: PipelineState = {"run_id": run.id, "script_id": script_id,
                                    "render_id": render_id, "brief": run.brief}
            try:
                _render(state, deps)
                _qa(state, deps)
                set_status(session, run, "awaiting_publish_approval")
            except Exception as exc:
                session.rollback()
                render.status = "failed"
                set_status(session, run, "failed", error=str(exc))
                session.commit()
                raise

    await asyncio.to_thread(_run)
    return render_id


async def publish_scheduled(ctx: dict[str, Any]) -> int:
    from kural.publish.service import publish_due

    del ctx
    with session_scope() as session:
        return await publish_due(session)


async def weekly_insights_cron(ctx: dict[str, Any]) -> str:
    # --- ws:F ---
    from kural.analytics.insights import generate_insights

    with session_scope() as session:
        report = generate_insights(session)
        return report.summary
    # --- ws:F end ---


async def release_watch(ctx: dict[str, Any]) -> str:
    del ctx
    settings = get_settings()
    if not settings.release_watch_enabled:
        return "disabled"
    from kural.radar.releases import watch_releases

    created = await watch_releases()
    return f"releases:{created}"


async def recover_runs(ctx: dict[str, Any]) -> None:
    """Retry missed notifications, never replay old render/publish checkpoints."""
    pending: list[tuple[Any, ...]] = []
    with session_scope() as session:
        for rid in session.scalars(select(Run.id).where(Run.status == "queued")):
            pending.append((rid, "run_pipeline", rid))
        for row in session.scalars(select(RenderRow).where(
            RenderRow.status == "queued", RenderRow.reviewed_version.is_not(None)
        )):
            pending.append((row.id, "render_script", row.script_id, row.id))
        for job in session.scalars(select(Job).where(
            Job.kind.in_(("pack.generate", "asset.render", "pack.regenerate", "footage_render")),
            Job.status == "queued",
        )):
            data = job.payload
            if job.kind == "pack.generate":
                pending.append((job.id, "generate_pack", data.get("project_id"),
                                data.get("formats"), job.id, data.get("run_id", "")))
            elif job.kind == "pack.regenerate":
                pending.append((job.id, "regenerate_asset", data.get("asset_id"),
                                data.get("instruction"), data.get("part"), job.id))
            elif job.kind == "asset.render":
                pending.append((job.id, "render_asset", data.get("asset_id"), job.id))
            else:
                pending.append((job.id, "footage_render", data.get("edit_id"), job.id))
        # An interrupted worker requeues claimed work. Duplicate delivery is ignored.
        expired = datetime.now(UTC) - timedelta(seconds=WorkerSettings.job_timeout + 60)
        from kural.jobs.service import requeue_expired_job

        for job in session.scalars(select(Job).where(
            Job.kind.in_(("run.research", "pack.generate", "asset.render",
                          "pack.regenerate", "footage_render")),
            Job.status == "running", Job.started_at < expired,
        ).with_for_update(skip_locked=True)):
            requeue_expired_job(session, job)
            if job.kind == "run.research":
                run = session.scalar(select(Run).where(Run.research_job_id == job.id))
                if run and run.status not in {"cancelled", "done"}:
                    run.status = "queued"
                    pending.append((run.id, "run_pipeline", run.id))
            elif job.kind == "pack.generate":
                data = job.payload
                pending.append((job.id, "generate_pack", data.get("project_id"),
                                data.get("formats"), job.id, data.get("run_id", "")))
            elif job.kind == "pack.regenerate":
                data = job.payload
                pending.append((job.id, "regenerate_asset", data.get("asset_id"),
                                data.get("instruction"), data.get("part"), job.id))
            elif job.kind == "asset.render":
                pending.append((job.id, "render_asset", job.payload.get("asset_id"), job.id))
            else:
                pending.append((job.id, "footage_render", job.payload.get("edit_id"), job.id))
    for args in pending:
        await notify_work(*args, redis=ctx["redis"])


async def startup(ctx: dict[str, Any]) -> None:
    configure_logging()
    configure_tracing("worker")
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
    try:
        await render_footage(edit_id, job_id)
    except Exception as exc:
        with session_scope() as session:
            job = session.get(Job, job_id)
            if job and job.kind == "footage_render" and job.status in {"queued", "running"}:
                update_job(session, job.id, status="error", error=str(exc))
        raise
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
    with session_scope() as session:
        job = claim_job(session, job_id, "pack.generate")
        if job is None:
            return job_id
        if (not run_id or not formats or job.payload.get("run_id") != run_id
            or job.payload.get("project_id") != project_id
            or job.payload.get("formats") != formats):
            update_job(session, job_id, status="error", error="Draft inputs missing or mismatched.")
            return job_id
        project = session.get(Project, project_id)
        run = session.get(Run, run_id)
        if (not project or not run or run.project_id != project_id or run.status != "done"
            or (job.parent_id and job.parent_id != run.research_job_id)
            or (not job.payload.get("manual") and (
                project.brief.get("auto_pack") is not True
                or project.brief.get("formats") != formats
            ))):
            update_job(session, job_id, status="error", error="Complete research before drafting.")
            return job_id
        project.status = "generating"

    def _run() -> None:
        with session_scope() as session:
            run = session.get(Run, run_id)
            raw = report_for(session, run_id)
            report = ResearchReport.model_validate(raw) if raw else None
            if not run or not report or not report.summary.strip():
                raise RuntimeError("Research report missing or empty. Retry research.")
            result = run_pack(
                project_id, formats, session, report=report.model_dump(), brief=run.brief,
                source_run_id=run_id,
            )
            current = session.get(Job, job_id, populate_existing=True, with_for_update=True)
            if not current or current.status != "running":
                session.rollback()
                return
            update_job(session, job_id, status="done", progress=1,
                       result={"assets": result["assets"]})
            project = session.get(Project, project_id)
            if project:
                project.status = "ready"

    try:
        await asyncio.to_thread(_run)
    except Exception as exc:
        with session_scope() as session:
            job = session.get(Job, job_id, with_for_update=True)
            if not job or job.status != "running":
                return job_id
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
            project = session.get(Project, project_id)
            if project is not None:
                project.status = "failed"
                session.add(project)
        raise
    return job_id


async def regenerate_asset(
    ctx: dict[str, Any],
    asset_id: str,
    instruction: str,
    part: int | None,
    job_id: str,
) -> str:
    from kural.assets.regenerate import apply_scoped_regenerate

    del ctx
    with session_scope() as session:
        job = claim_job(session, job_id, "pack.regenerate")
        if not job:
            return job_id
        asset = session.get(Asset, asset_id)
        if asset is None or job.payload.get("asset_id") != asset_id:
            update_job(session, job_id, status="error", error="asset not found")
            return job_id
        payload_instruction = str(job.payload.get("instruction") or instruction or "")
        payload_part = job.payload.get("part") if job.payload.get("part") is not None else part
        kind = asset.kind
        current_version = asset.current_version

    def _run() -> None:
        with session_scope() as session:
            asset = session.get(Asset, asset_id)
            version = None
            if asset is not None:
                version = session.scalars(
                    select(AssetVersion).where(
                        AssetVersion.asset_id == asset.id,
                        AssetVersion.version == asset.current_version,
                    )
                ).first()
            job = session.get(Job, job_id, with_for_update=True)
            if not job or job.status != "running":
                session.rollback()
                return
            if asset is None or version is None:
                update_job(session, job_id, status="error", error="asset not found")
                return
            if asset.current_version != current_version:
                update_job(
                    session, job_id, status="error",
                    error="The draft changed before regenerate finished.",
                )
                return
            before = dict(version.doc or {})
            after = apply_scoped_regenerate(kind, before, payload_instruction, payload_part)
            update_job(
                session,
                job_id,
                status="done",
                progress=1.0,
                result={
                    "status": "proposed",
                    "asset_id": asset_id,
                    "kind": kind,
                    "part": payload_part,
                    "instruction": payload_instruction,
                    "base_version": current_version,
                    "before": before,
                    "after": after,
                },
            )

    try:
        await asyncio.to_thread(_run)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
        raise
    return job_id


async def render_asset(ctx: dict[str, Any], asset_id: str, job_id: str) -> str:
    from kural.assets.render import render_asset as render_stills
    from kural.assets.render import render_reel_revision
    from kural.assets.schema import RENDERABLE_FORMATS

    del ctx
    with session_scope() as session:
        job = claim_job(session, job_id, "asset.render")
        if job is None:
            return job_id
        reviewed = job.payload.get("reviewed_version")
        version_id = job.payload.get("asset_version_id")
        if not reviewed or job.payload.get("asset_id") != asset_id:
            update_job(session, job_id, status="error", error="Explicit review required.")
            return job_id
    try:
        with session_scope() as session:
            asset = session.get(Asset, asset_id, with_for_update=True)
            version = session.get(AssetVersion, version_id) if version_id else None
            if version is None and asset is not None:
                version = session.scalars(select(AssetVersion).where(
                    AssetVersion.asset_id == asset_id, AssetVersion.version == reviewed
                )).first()
            if (not asset or version is None or not version.approved
                or version.version != reviewed or asset.kind not in RENDERABLE_FORMATS):
                update_job(
                    session, job_id, status="error", error="Review the chosen revision first."
                )
                return job_id
            if asset.kind == "reel":
                manifest = await render_reel_revision(session, asset, version, job_id)
            else:
                manifest = await render_stills(session, asset, version, job_id)
            version.manifest = manifest
            version.files = list(manifest.get("files") or [])
            if asset.current_version == version.version:
                asset.status = "rendered"
            update_job(session, job_id, status="done", progress=1, result=manifest)
    except Exception as exc:
        with session_scope() as session:
            update_job(session, job_id, status="error", error=str(exc), progress=1.0)
        raise
    return job_id


# --- end ws:E ---


async def expire_traces(ctx: dict[str, Any]) -> int:
    from kural.telemetry.query import expire

    del ctx
    with session_scope() as session:
        return expire(session)


class WorkerSettings:
    functions: ClassVar[list[Any]] = [
        traced_job(fn) for fn in (
            ping,
            run_pipeline,
            resume_pipeline,
            render_script,
            media_ingest,
            footage_render,
            release_watch,
            generate_pack,
            regenerate_asset,
            render_asset,
            publish_scheduled,
            weekly_insights_cron,
        )
    ]
    cron_jobs: ClassVar[list[Any]] = [
        cron(recover_runs, second={0, 30}),
        cron(publish_scheduled, second={0}),
        cron(release_watch, minute={0, 30}),
        cron(weekly_insights_cron, weekday=0, hour=3, minute=30),
        cron(expire_traces, hour=4, minute=15),
    ]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    health_check_interval = 30
    max_jobs = 4
    job_timeout = 3600
