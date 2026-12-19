"""Script subgraph: hooks, narration, scene direction, validation, critic, captions.

``run_script`` is the entry point M6 calls. It returns ``reel`` and ``captions`` in state.
"""

from __future__ import annotations

from typing import Any, cast

from langgraph.graph import END, START, StateGraph

from kural.agents.research.state import Brief, ResearchReport
from kural.agents.script.nodes import (
    make_caption_writer,
    make_critic,
    make_hook_generator,
    make_scene_director,
    make_script_writer,
    make_validate,
)
from kural.agents.script.state import ScriptState
from kural.config import Settings, get_settings
from kural.llm.budget import RunBudget, budget_scope
from kural.llm.client import get_llm


def build_script_graph(
    *,
    chat: Any,
    reasoner: Any,
    settings: Settings | None = None,
    checkpointer: Any | None = None,
) -> Any:
    cfg = settings or get_settings()
    graph = StateGraph(ScriptState)
    graph.add_node("hook_generator", cast(Any, make_hook_generator(chat, reasoner)))
    graph.add_node("script_writer", cast(Any, make_script_writer(chat)))
    graph.add_node("scene_director", cast(Any, make_scene_director(chat, cfg)))
    graph.add_node("validate", cast(Any, make_validate()))
    graph.add_node("critic", cast(Any, make_critic(reasoner)))
    graph.add_node("caption_writer", cast(Any, make_caption_writer(chat, cfg)))

    graph.add_edge(START, "hook_generator")
    graph.add_edge("hook_generator", "script_writer")
    graph.add_edge("script_writer", "scene_director")
    graph.add_edge("scene_director", "validate")
    graph.add_conditional_edges("validate", _after_validate)
    graph.add_conditional_edges("critic", _after_critic)
    graph.add_edge("caption_writer", END)
    return graph.compile(checkpointer=checkpointer)


def run_script(
    report: dict[str, Any] | ResearchReport,
    *,
    brief: dict[str, Any] | Brief | None = None,
    sources: list[dict[str, Any]] | None = None,
    chat: Any | None = None,
    reasoner: Any | None = None,
    budget: RunBudget | None = None,
    settings: Settings | None = None,
    checkpointer: Any | None = None,
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Run the script subgraph and return state containing ``reel`` and ``captions``."""
    cfg = settings or get_settings()
    report_model = (
        report if isinstance(report, ResearchReport) else ResearchReport.model_validate(report)
    )
    if isinstance(brief, Brief):
        brief_model = brief
    elif isinstance(brief, dict):
        brief_model = Brief.model_validate(brief)
    else:
        brief_model = Brief(topic="untitled topic")

    active_budget = budget or RunBudget.from_settings(cfg)
    graph = build_script_graph(
        chat=chat or get_llm("chat"),
        reasoner=reasoner or get_llm("reasoner"),
        settings=cfg,
        checkpointer=checkpointer,
    )
    initial: ScriptState = {
        "report": report_model.model_dump(),
        "brief": brief_model.model_dump(),
        "validate_attempts": 0,
        "critic_rounds": 0,
        "sources": sources or [],
        "visited": [],
    }
    config = {"configurable": {"thread_id": thread_id or "script"}}
    with budget_scope(active_budget):
        if checkpointer is None:
            final = graph.invoke(initial)
        else:
            snapshot = graph.get_state(config)
            if snapshot.next:
                final = graph.invoke(None, config)
            elif snapshot.values and snapshot.values.get("reel"):
                final = snapshot.values
            else:
                final = graph.invoke(initial, config)
    state = dict(final)
    state["budget_used"] = active_budget.snapshot()
    return state


def _after_validate(state: ScriptState) -> str:
    if state.get("reel_valid"):
        return "critic"
    if int(state.get("validate_attempts") or 0) < 3:
        return "scene_director"
    return "critic"


def _after_critic(state: ScriptState) -> str:
    if state.get("revise"):
        return "script_writer"
    return "caption_writer"
