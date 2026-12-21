"""Run only research and drafts. Old parent checkpoints have no execution authority."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypedDict

from sqlalchemy import update
from sqlalchemy.orm import Session

from kural.agents.research.graph import persist_research, run_research
from kural.agents.research.state import ResearchReport
from kural.agents.script.graph import run_script
from kural.config import Settings, get_settings
from kural.db.models import Job, Project, RenderRow, Run, ScriptRow, VoiceProfile, VoiceSample
from kural.db.repo import latest_script, report_for, set_status
from kural.events import publish_event
from kural.jobs.service import claim_job, create_job, update_job
from kural.llm.budget import RunBudget
from kural.llm.runtime import llm_pair
from kural.reel.schema import ReelDoc
from kural.render.client import HttpRenderer, Renderer
from kural.render.qa import run_qa
from kural.settings_store import resolved_branding

log = logging.getLogger("kural.pipeline")

QaFn = Callable[..., dict[str, Any]]


class PipelineState(TypedDict, total=False):
    run_id: str
    topic: str
    brief: dict[str, Any]
    report: dict[str, Any]
    sources: list[dict[str, Any]]
    reel: dict[str, Any]
    captions: dict[str, Any]
    critic: dict[str, Any]
    script_id: str
    render_id: str
    qa: dict[str, Any]
    error: str


@dataclass
class PipelineDeps:
    settings: Settings
    session: Session
    checkpointer: Any
    chat: Any
    reasoner: Any
    renderer: Renderer
    search_provider: Any | None = None
    fetch: Any | None = None
    qa_fn: QaFn = field(default=run_qa)


def _run(deps: PipelineDeps, run_id: str) -> Run:
    run = deps.session.get(Run, run_id)
    if run is None:
        raise RuntimeError(f"unknown run {run_id}")
    return run


def _mark(deps: PipelineDeps, run_id: str, status: str, node: str, message: str) -> None:
    run = _run(deps, run_id)
    set_status(deps.session, run, status)
    deps.session.commit()
    publish_event(run_id, type="status", node=node, message=message, status=status)
    log.info(message, extra={"run_id": run_id, "node": node, "status": status})


def _research(state: PipelineState, deps: PipelineDeps) -> PipelineState:
    run_id = state["run_id"]
    publish_event(run_id, type="node_start", node="research", message="Research started",
                  status="researching")
    brief = state.get("brief") or {}
    budget = RunBudget.from_settings(deps.settings, run_id=run_id, session=deps.session)
    # Persist just once below. The budget still records usage in the caller's session.
    result = run_research(
        str(state.get("topic") or brief.get("topic") or ""),
        audience=str(brief.get("audience") or "") or None,
        angle=str(brief.get("angle") or "") or None,
        target_seconds=int(brief.get("target_seconds") or 45),
        run_id=run_id,
        chat=deps.chat,
        reasoner=deps.reasoner,
        search_provider=deps.search_provider,
        fetch=deps.fetch,
        budget=budget,
        settings=deps.settings,
        checkpointer=deps.checkpointer,
        thread_id=f"{run_id}:research",
    )
    report = ResearchReport.model_validate(result.get("report"))
    if not report.summary.strip():
        raise RuntimeError("Research returned an empty report; retry research.")
    persist_research(deps.session, run_id, result, strict=True)
    publish_event(run_id, type="node_end", node="research", message="Research finished")
    return {
        "report": result.get("report") or {},
        "sources": result.get("sources") or [],
        "brief": result.get("brief") or brief,
    }


def _script(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    _mark(deps, run_id, "scripting", "script", "Script started")
    publish_event(run_id, type="node_start", node="script", message="Script started")
    existing = latest_script(deps.session, run_id)
    if existing is not None and existing.reel_doc:
        publish_event(run_id, type="node_end", node="script", message="Reused stored script")
        return {
            "reel": dict(existing.reel_doc),
            "captions": dict(existing.captions or {}),
            "critic": dict(existing.critic or {}),
            "script_id": existing.id,
        }
    branding = resolved_branding(deps.settings)
    settings = deps.settings.model_copy(
        update={
            "brand": branding["brand"],
            "handle": branding["handle"],
            "voice": branding["voice"],
        }
    )
    budget = RunBudget.from_settings(settings, run_id=run_id, session=deps.session)
    result = run_script(
        state.get("report") or {"summary": ""},
        brief=state.get("brief") or {"topic": state.get("topic") or "untitled"},
        sources=state.get("sources") or [],
        chat=deps.chat,
        reasoner=deps.reasoner,
        budget=budget,
        settings=settings,
        checkpointer=deps.checkpointer,
        thread_id=f"{run_id}:script",
    )
    reel = dict(result.get("reel") or {})
    captions = dict(result.get("captions") or {})
    critic = dict(result.get("critic") or {})
    script_id = uuid.uuid4().hex[:12]
    deps.session.add(
        ScriptRow(
            id=script_id,
            run_id=run_id,
            version=1,
            reel_doc=reel,
            critic=critic,
            captions=captions,
            approved=False,
        )
    )
    deps.session.flush()
    publish_event(run_id, type="node_end", node="script", message="Script finished")
    return {"reel": reel, "captions": captions, "critic": critic, "script_id": script_id}


def _maybe_prebuilt_voice(
    deps: PipelineDeps, reel: dict[str, Any], render_id: str
) -> dict[str, Any]:
    from sqlalchemy import select

    from kural.voice.synth import synthesize_reel

    profile = deps.session.scalars(
        select(VoiceProfile).where(VoiceProfile.is_default.is_(True))
    ).first()
    if profile is None or getattr(profile, "engine", "kokoro") == "kokoro":
        return reel
    samples = deps.session.scalars(
        select(VoiceSample).where(VoiceSample.profile_id == profile.id)
    ).all()
    job_dir = Path(deps.settings.data_dir) / "jobs" / render_id
    job_dir.mkdir(parents=True, exist_ok=True)
    profile_dict = {
        "id": profile.id,
        "engine": profile.engine,
        "default_emotion": profile.default_emotion,
        "emotion_params": profile.emotion_params,
        "lexicon": profile.lexicon,
    }
    sample_rows = [
        {"path": sample.path, "emotion": sample.emotion, "qa": sample.qa} for sample in samples
    ]

    async def _run() -> None:
        await synthesize_reel(profile_dict, reel, job_dir, samples=sample_rows)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_run())
    else:
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(lambda: asyncio.run(_run())).result()
    meta = dict(reel.get("meta") or {})
    meta["audioMode"] = "prebuilt"
    updated = dict(reel)
    updated["meta"] = meta
    return updated


def _prepare_visuals(deps: PipelineDeps, reel: dict[str, Any], render_id: str) -> dict[str, Any]:
    """Fetch and generate the approved shot list's assets. A failure keeps the reel renderable."""
    scenes = reel.get("scenes") or []
    if not any(((s.get("visual") or {}).get("backdrop") or {}).get("kind") in
               {"archive", "still", "clip"} for s in scenes):
        return reel
    import asyncio

    from kural.gpu.client import GpuClient
    from kural.visuals.prepare import prepare_visuals

    try:
        prepared, report = asyncio.run(prepare_visuals(
            reel, data_dir=deps.settings.data_dir, gpu=GpuClient(),
        ))
    except Exception:
        logging.getLogger(__name__).exception("visual asset preparation failed for %s", render_id)
        return reel
    for note in report.notes:
        logging.getLogger(__name__).info("visuals %s: %s", render_id, note)
    return prepared


def _render(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    render_id = state["render_id"]
    row = deps.session.get(RenderRow, render_id)
    script = deps.session.get(ScriptRow, state["script_id"])
    if (
        row is None or row.status != "running" or script is None
        or row.script_id != script.id or script.run_id != run_id
        or not script.approved or script.reviewed_version != script.version
        or row.reviewed_version != script.version
    ):
        raise RuntimeError("Review the current script before rendering.")
    _mark(deps, run_id, "rendering", "render", "Render started")
    publish_event(run_id, type="node_start", node="render", message="Render started")
    reel = dict(script.reel_doc)
    # --- ws:A ---
    from kural.brand.inject import inject_active_brand

    reel = inject_active_brand(deps.session, reel)
    # --- ws:A ---
    ReelDoc.model_validate(reel)
    reel = _prepare_visuals(deps, reel, render_id)
    # --- ws:C ---
    reel = _maybe_prebuilt_voice(deps, reel, render_id)
    # --- end ws:C ---
    result = deps.renderer.render(render_id, reel)
    row.status = result.status
    row.progress = result.progress
    row.mp4_path = result.mp4_path
    row.thumb_path = result.thumb_path
    deps.session.add(row)
    deps.session.commit()
    if result.status != "done":
        raise RuntimeError(result.error or "render failed")
    publish_event(
        run_id,
        type="progress",
        node="render",
        message="Render finished",
        progress=1.0,
        status="rendering",
    )
    return {"render_id": render_id, "reel": reel, "script_id": script.id}


def _qa(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    _mark(deps, run_id, "qa", "qa", "QA started")
    render_id = str(state.get("render_id") or "")
    row = deps.session.get(RenderRow, render_id)
    if row is None or not row.mp4_path:
        raise RuntimeError("no render to QA")
    brief = state.get("brief") or {}
    target = float(brief.get("target_seconds") or 45)
    mp4 = Path(deps.settings.data_dir) / row.mp4_path
    report = deps.qa_fn(mp4, target_seconds=target, timeline_path=mp4.with_name("timeline.json"))
    row.qa = report
    deps.session.add(row)
    deps.session.commit()
    if not report.get("passed"):
        publish_event(run_id, type="log", node="qa", message="QA failed", status="qa")
        raise RuntimeError("QA failed")
    publish_event(run_id, type="node_end", node="qa", message="QA passed")
    return {"qa": report}


def execute_run(
    run_id: str,
    *,
    session: Session,
    checkpointer: Any,
    settings: Settings | None = None,
    resume: dict[str, Any] | None = None,
    deps: PipelineDeps | None = None,
) -> dict[str, Any]:
    # Never resume the old graph: it may already be past either approval gate.
    if resume is not None:
        return {}
    claimed = session.scalar(
        update(Run).where(Run.id == run_id, Run.status == "queued")
        .values(status="researching", auto_approve=False, resume_payload=None)
        .returning(Run.id)
    )
    if not claimed:
        return {}
    run = session.get(Run, run_id)
    assert run is not None
    if run.research_job_id and not claim_job(session, run.research_job_id, "run.research"):
        session.rollback()
        return {}
    session.commit()
    cfg = settings or get_settings()
    try:
        if deps is None:
            chat, reasoner = llm_pair(cfg)
            deps = PipelineDeps(
                settings=cfg,
                session=session,
                checkpointer=checkpointer,
                chat=chat,
                reasoner=reasoner,
                renderer=HttpRenderer(cfg),
            )
        state: PipelineState = {"run_id": run_id, "topic": run.topic, "brief": run.brief}
        research = _research(state, deps)
        session.refresh(run, with_for_update=True)
        if run.status != "researching":
            session.rollback()
            return {}
        if not report_for(session, run_id):
            raise RuntimeError("Report was not saved; retry research.")
        result: dict[str, Any] = {}
        if run.project_id:
            # Project runs never enter the legacy ScriptRow writer.
            project = session.get(Project, run.project_id, with_for_update=True)
            if project is None:
                raise RuntimeError("Project not found.")
            project.status = "ready"
            # Pre-upgrade runs already had a separate pack job. Never create a second.
            if run.research_job_id and run.brief.get("auto_pack"):
                pack = create_job(session, "pack.generate", {
                    "project_id": project.id, "run_id": run_id, "formats": run.brief["formats"],
                }, parent_id=run.research_job_id)
                project.status = "generating"
                result["pack_job_id"] = pack.id
            status = "done"
        else:
            state.update(research)
            result = _script(state, deps)
            status = "awaiting_script_approval"
        if run.research_job_id:
            job = session.get(
                Job, run.research_job_id, populate_existing=True, with_for_update=True
            )
            if job is None or job.status != "running":
                session.rollback()
                return {}
            update_job(session, job.id, status="done", progress=1, result={
                key: value for key, value in result.items() if key in {"pack_job_id", "script_id"}
            })
        set_status(session, run, status)
        session.commit()
    except Exception as exc:
        session.rollback()
        _fail(session, run_id, str(exc))
        raise
    publish_event(run_id, type="status", node="pipeline", message="Draft workflow complete",
                  status=status)
    return result


def _fail(session: Session, run_id: str, error: str) -> None:
    run = session.get(Run, run_id)
    if run is None or run.status == "cancelled":
        return
    if run.research_job_id:
        update_job(session, run.research_job_id, status="error", error=error)
    if run.project_id and (project := session.get(Project, run.project_id)):
        project.status = "failed"
    set_status(session, run, "failed", error=error)
    session.commit()
    publish_event(run_id, type="status", node="pipeline", message=error, status="failed")
    log.error(error, extra={"run_id": run_id, "status": "failed"})
