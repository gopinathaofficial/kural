"""Parent pipeline: research, script, approval gates, render, QA, publish."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy.orm import Session

from kural.agents.research.graph import persist_research, run_research
from kural.agents.script.graph import run_script
from kural.config import Settings, get_settings
from kural.db.models import RenderRow, Run, ScriptRow, VoiceProfile, VoiceSample
from kural.db.repo import latest_script, run_cost, set_status
from kural.events import publish_event
from kural.llm.budget import RunBudget
from kural.llm.runtime import MissingDeepSeekKey, llm_pair
from kural.publish.service import publish_render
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
    auto_approve: bool
    report: dict[str, Any]
    sources: list[dict[str, Any]]
    reel: dict[str, Any]
    captions: dict[str, Any]
    critic: dict[str, Any]
    script_id: str
    render_id: str
    qa: dict[str, Any]
    resume: dict[str, Any]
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
    skip_publish: bool = False


def build_pipeline(deps: PipelineDeps) -> Any:
    graph = StateGraph(PipelineState)
    graph.add_node("research", lambda state: _research(state, deps))
    graph.add_node("script", lambda state: _script(state, deps))
    graph.add_node("approve_script", lambda state: _approve_script(state, deps))
    graph.add_node("render", lambda state: _render(state, deps))
    graph.add_node("qa", lambda state: _qa(state, deps))
    graph.add_node("approve_publish", lambda state: _approve_publish(state, deps))
    graph.add_node("publish", lambda state: _publish(state, deps))

    graph.add_edge(START, "research")
    graph.add_edge("research", "script")
    graph.add_edge("script", "approve_script")
    graph.add_edge("approve_script", "render")
    graph.add_edge("render", "qa")
    graph.add_edge("qa", "approve_publish")
    graph.add_edge("approve_publish", "publish")
    graph.add_edge("publish", END)
    return graph.compile(checkpointer=deps.checkpointer)


def run_pipeline_graph(
    run_id: str,
    deps: PipelineDeps,
    *,
    resume: dict[str, Any] | None = None,
) -> dict[str, Any]:
    graph = build_pipeline(deps)
    config = {"configurable": {"thread_id": run_id}}
    snapshot = graph.get_state(config)
    if resume is not None:
        result = graph.invoke(Command(resume=resume), config)
    elif snapshot.next:
        result = graph.invoke(None, config)
    else:
        run = deps.session.get(Run, run_id)
        if run is None:
            raise RuntimeError(f"unknown run {run_id}")
        brief = dict(run.brief or {})
        initial: PipelineState = {
            "run_id": run_id,
            "topic": run.topic,
            "brief": brief,
            "auto_approve": bool(run.auto_approve or deps.settings.auto_approve),
        }
        result = graph.invoke(initial, config)
    return dict(result)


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


def _research(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    _mark(deps, run_id, "researching", "research", "Research started")
    publish_event(run_id, type="node_start", node="research", message="Research started")
    brief = state.get("brief") or {}
    budget = RunBudget.from_settings(deps.settings, run_id=run_id, session=deps.session)
    result = run_research(
        str(state.get("topic") or brief.get("topic") or ""),
        audience=str(brief.get("audience") or "") or None,
        angle=str(brief.get("angle") or "") or None,
        target_seconds=int(brief.get("target_seconds") or 45),
        session=deps.session,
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
    persist_research(deps.session, run_id, result)
    deps.session.commit()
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
    deps.session.commit()
    publish_event(run_id, type="node_end", node="script", message="Script finished")
    return {"reel": reel, "captions": captions, "critic": critic, "script_id": script_id}


def _approve_script(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    auto = bool(state.get("auto_approve") or deps.settings.auto_approve)
    if auto:
        _approve_script_row(deps, state.get("script_id"))
        return {"resume": {"action": "approve"}}
    _mark(
        deps,
        run_id,
        "awaiting_script_approval",
        "approve_script",
        "Waiting for script approval",
    )
    decision = interrupt({"gate": "approve_script", "script_id": state.get("script_id")})
    payload = decision if isinstance(decision, dict) else {"action": str(decision)}
    action = str(payload.get("action") or "approve")
    if action == "regenerate":
        return _script(state, deps)
    if action == "edit":
        reel = payload.get("payload") or payload.get("reel") or state.get("reel")
        if isinstance(reel, dict):
            ReelDoc.model_validate(reel)
            _save_reel(deps, state.get("script_id"), reel)
            state = {**state, "reel": reel}
    _approve_script_row(deps, state.get("script_id"))
    return {"reel": state.get("reel") or {}, "resume": payload}


def _approve_script_row(deps: PipelineDeps, script_id: str | None) -> None:
    if not script_id:
        return
    row = deps.session.get(ScriptRow, script_id)
    if row is not None:
        row.approved = True
        deps.session.add(row)
        deps.session.commit()


def _save_reel(deps: PipelineDeps, script_id: str | None, reel: dict[str, Any]) -> None:
    if not script_id:
        return
    row = deps.session.get(ScriptRow, script_id)
    if row is None:
        return
    row.reel_doc = reel
    row.version = int(row.version or 1) + 1
    deps.session.add(row)
    deps.session.commit()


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


def _render(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    _mark(deps, run_id, "rendering", "render", "Render started")
    publish_event(run_id, type="node_start", node="render", message="Render started")
    script_id = str(state.get("script_id") or "")
    script = (
        deps.session.get(ScriptRow, script_id) if script_id else latest_script(deps.session, run_id)
    )
    if script is None:
        raise RuntimeError("no script to render")
    reel = dict(state.get("reel") or script.reel_doc)
    # --- ws:A ---
    from kural.brand.inject import inject_active_brand

    reel = inject_active_brand(deps.session, reel)
    # --- ws:A ---
    ReelDoc.model_validate(reel)
    render_id = uuid.uuid4().hex[:12]
    row = RenderRow(id=render_id, script_id=script.id, status="running", progress=0.0)
    deps.session.add(row)
    deps.session.commit()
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


def _approve_publish(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    auto = bool(state.get("auto_approve") or deps.settings.auto_approve)
    if auto:
        return {"resume": {"action": "approve"}}
    _mark(
        deps,
        run_id,
        "awaiting_publish_approval",
        "approve_publish",
        "Waiting for publish approval",
    )
    decision = interrupt({"gate": "approve_publish", "render_id": state.get("render_id")})
    payload = decision if isinstance(decision, dict) else {"action": str(decision)}
    return {"resume": payload}


def _publish(state: PipelineState, deps: PipelineDeps) -> dict[str, Any]:
    run_id = state["run_id"]
    _mark(deps, run_id, "publishing", "publish", "Publish started")
    if deps.skip_publish:
        _mark(deps, run_id, "done", "publish", "Publish skipped")
        return {}
    render_id = str(state.get("render_id") or "")
    row = deps.session.get(RenderRow, render_id)
    if row is None:
        raise RuntimeError("no render to publish")
    posts = _run_coro(
        publish_render(
            deps.session,
            row,
            ["youtube", "instagram"],
            captions=state.get("captions") or {},
            settings=deps.settings,
        )
    )
    deps.session.commit()
    run = _run(deps, run_id)
    run.cost_usd = run_cost(deps.session, run_id)
    set_status(deps.session, run, "done")
    deps.session.commit()
    publish_event(
        run_id,
        type="status",
        node="publish",
        message=f"Published {len(posts)} posts",
        status="done",
    )
    return {}


def execute_run(
    run_id: str,
    *,
    session: Session,
    checkpointer: Any,
    settings: Settings | None = None,
    resume: dict[str, Any] | None = None,
    deps: PipelineDeps | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    run = session.get(Run, run_id)
    if run is None:
        raise RuntimeError(f"unknown run {run_id}")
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
        result = run_pipeline_graph(run_id, deps, resume=resume)
        graph = build_pipeline(deps)
        snapshot = graph.get_state({"configurable": {"thread_id": run_id}})
        if snapshot.next:
            return result
        run = session.get(Run, run_id)
        if run is not None and run.status not in {"done", "failed"}:
            set_status(session, run, "done")
            session.commit()
        return result
    except MissingDeepSeekKey as exc:
        _fail(session, run_id, str(exc))
        raise
    except Exception as exc:
        _fail(session, run_id, str(exc))
        raise


def _run_coro(coro: Coroutine[Any, Any, Any]) -> Any:
    """Run an async publisher from sync graph code, including inside arq's loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _fail(session: Session, run_id: str, error: str) -> None:
    run = session.get(Run, run_id)
    if run is None:
        return
    set_status(session, run, "failed", error=error)
    session.commit()
    publish_event(run_id, type="status", node="pipeline", message=error, status="failed")
    log.error(error, extra={"run_id": run_id, "status": "failed"})
