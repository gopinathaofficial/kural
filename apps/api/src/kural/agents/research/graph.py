"""Deep-research LangGraph: intake, plan, parallel researchers, gap loop, fact check.

``run_research`` is the entry point M6 calls. It runs without Postgres and
returns the report in state. Pass ``session`` to persist sources, notes, and the report.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, cast

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from sqlalchemy.orm import Session

from kural.agents.research.nodes.fact_checker import make_fact_checker
from kural.agents.research.nodes.gap_check import make_gap_check
from kural.agents.research.nodes.intake import intake
from kural.agents.research.nodes.planner import make_planner
from kural.agents.research.nodes.researcher import FetchFn, make_researcher
from kural.agents.research.nodes.source_router import make_source_router
from kural.agents.research.nodes.synthesizer import make_synthesizer
from kural.agents.research.state import ResearchState
from kural.config import Settings, get_settings
from kural.llm.budget import RunBudget, budget_scope
from kural.llm.client import get_llm
from kural.tools.fetch import FetchResult, fetch_url
from kural.tools.search import SearchProvider, SearxngSearch


def build_research_graph(
    *,
    chat: Any,
    reasoner: Any,
    search: SearchProvider,
    fetch: FetchFn,
    settings: Settings | None = None,
    checkpointer: Any | None = None,
) -> Any:
    cfg = settings or get_settings()
    graph = StateGraph(ResearchState)
    graph.add_node("intake", intake)
    graph.add_node("planner", cast(Any, make_planner(reasoner)))
    graph.add_node("source_router", cast(Any, make_source_router(chat)))
    graph.add_node(
        "researcher",
        cast(Any, make_researcher(chat, search, fetch, max_parallel=cfg.max_parallel_researchers)),
    )
    graph.add_node("synthesizer", cast(Any, make_synthesizer(chat)))
    graph.add_node("gap_check", cast(Any, make_gap_check(cfg)))
    graph.add_node("fact_checker", cast(Any, make_fact_checker(reasoner)))

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "planner")
    graph.add_edge("planner", "source_router")
    graph.add_conditional_edges("source_router", _route_after_planner)
    graph.add_edge("researcher", "synthesizer")
    graph.add_edge("synthesizer", "gap_check")
    graph.add_conditional_edges("gap_check", _route_after_gap)
    graph.add_edge("fact_checker", END)
    return graph.compile(checkpointer=checkpointer)


def run_research(
    topic: str,
    *,
    audience: str | None = None,
    angle: str | None = None,
    target_seconds: int | None = None,
    session: Session | None = None,
    run_id: str | None = None,
    chat: Any | None = None,
    reasoner: Any | None = None,
    search_provider: SearchProvider | None = None,
    fetch: Callable[[str], FetchResult] | None = None,
    budget: RunBudget | None = None,
    settings: Settings | None = None,
    checkpointer: Any | None = None,
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Run the research subgraph and return the final state, including ``report``."""
    cfg = settings or get_settings()
    rid = run_id or uuid.uuid4().hex[:12]
    active_budget = budget or RunBudget.from_settings(cfg, run_id=rid, session=session)
    if active_budget.run_id is None:
        active_budget.run_id = rid
    if session is not None and active_budget.session is None:
        active_budget.session = session

    graph = build_research_graph(
        chat=chat or get_llm("chat"),
        reasoner=reasoner or get_llm("reasoner"),
        search=search_provider or SearxngSearch(settings=cfg),
        fetch=fetch or (lambda url: fetch_url(url, data_dir=cfg.data_dir)),
        settings=cfg,
        checkpointer=checkpointer,
    )
    initial: ResearchState = {
        "topic": topic,
        "run_id": rid,
        "iteration": 0,
        "notes": [],
        "sources": [],
        "visited": [],
    }
    if audience:
        initial["audience"] = audience
    if angle:
        initial["angle"] = angle
    if target_seconds is not None:
        initial["target_seconds"] = target_seconds

    config = {"configurable": {"thread_id": thread_id or f"{rid}:research"}}
    with budget_scope(active_budget):
        if checkpointer is None:
            final = graph.invoke(initial)
        else:
            snapshot = graph.get_state(config)
            if snapshot.next:
                final = graph.invoke(None, config)
            elif snapshot.values and snapshot.values.get("report"):
                final = snapshot.values
            else:
                final = graph.invoke(initial, config)
    state = dict(final)
    state["run_id"] = rid
    state["budget_used"] = active_budget.snapshot()
    if session is not None:
        persist_research(session, rid, state)
    return state


def persist_research(
    session: Session, run_id: str, state: dict[str, Any], *, strict: bool = False
) -> None:
    """Offline callers can opt out of persistence failures; draft jobs must not."""
    try:
        from kural.db.models import NoteRow, ReportRow, SourceRow

        with session.begin_nested():
            for source in state.get("sources") or []:
                sid = str(source.get("id") or "")
                if not sid:
                    continue
                session.merge(
                    SourceRow(
                        id=f"{run_id}:{sid}",
                        run_id=run_id,
                        url=str(source.get("url") or ""),
                        title=str(source.get("title") or ""),
                        domain=str(source.get("domain") or ""),
                        score=float(source.get("score") or 0.0),
                        fetched_at=datetime.now(UTC),
                        excerpt=str(source.get("excerpt") or ""),
                        source_type=str(source.get("source_type") or "web"),
                        engagement=dict(source.get("engagement") or {}),
                        status=str(
                            source.get("status")
                            or (
                                "success"
                                if source.get("excerpt") or source.get("url")
                                else "empty"
                            )
                        ),
                        retrieved_at=datetime.now(UTC),
                    )
                )
            _persist_source_docs(session, run_id, state)
            for note in state.get("notes") or []:
                session.add(
                    NoteRow(
                        run_id=run_id,
                        subq_id=str(note.get("subq_id") or ""),
                        claim=str(note.get("claim") or ""),
                        evidence=str(note.get("evidence_quote") or ""),
                        source_id=str(note.get("source_id") or ""),
                        confidence=float(note.get("confidence") or 0.0),
                    )
                )
            report = state.get("report")
            if isinstance(report, dict):
                session.merge(ReportRow(run_id=run_id, report=report))
    except Exception:
        if strict:
            raise
        return


def _persist_source_docs(session: Session, run_id: str, state: dict[str, Any]) -> None:
    from ulid import ULID

    from kural.db.models import SourceDoc as SourceDocRow

    for source in state.get("sources") or []:
        session.add(
            SourceDocRow(
                id=str(ULID()),
                run_id=run_id,
                source_type=str(source.get("source_type") or "web"),
                url=str(source.get("url") or ""),
                title=str(source.get("title") or ""),
                engagement=dict(source.get("engagement") or {}),
                text=str(source.get("excerpt") or ""),
                raw={"source_id": source.get("id")},
                score=float(source.get("score") or 0.0),
            )
        )


def _route_after_planner(state: ResearchState) -> str | list[Send]:
    if state.get("force_synth") or not state.get("sub_questions"):
        return "synthesizer"
    brief = state.get("brief") or {}
    topic = str(state.get("topic") or "")
    return [
        Send("researcher", {"subq": subq, "topic": topic, "brief": brief})
        for subq in state["sub_questions"]
    ]


def _route_after_gap(state: ResearchState) -> str | list[Send]:
    if not state.get("continue_gaps") or not state.get("sub_questions"):
        return "fact_checker"
    brief = state.get("brief") or {}
    topic = str(state.get("topic") or "")
    return [
        Send("researcher", {"subq": subq, "topic": topic, "brief": brief})
        for subq in state["sub_questions"]
    ]
