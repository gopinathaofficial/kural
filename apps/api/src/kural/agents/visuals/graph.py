"""Visual director graph: beat_analyzer -> shot_planner -> asset_resolver -> validate -> preview."""

from __future__ import annotations

from typing import Any, cast

from langgraph.graph import END, START, StateGraph

from kural.agents.visuals.nodes import (
    make_asset_resolver,
    make_beat_analyzer,
    make_preview,
    make_shot_planner,
    make_validate,
)
from kural.agents.visuals.schemas import VisualBudget, VisualState
from kural.llm.budget import RunBudget, budget_scope
from kural.llm.client import get_llm


def build_visuals_graph(*, chat: Any, budget: VisualBudget | None = None) -> Any:
    limits = budget or VisualBudget()
    graph = StateGraph(VisualState)
    graph.add_node("beat_analyzer", cast(Any, make_beat_analyzer(chat)))
    graph.add_node("shot_planner", cast(Any, make_shot_planner(chat, limits)))
    graph.add_node("asset_resolver", cast(Any, make_asset_resolver(limits)))
    graph.add_node("validate", cast(Any, make_validate(limits)))
    graph.add_node("preview", cast(Any, make_preview()))
    graph.add_edge(START, "beat_analyzer")
    graph.add_edge("beat_analyzer", "shot_planner")
    graph.add_edge("shot_planner", "asset_resolver")
    graph.add_edge("asset_resolver", "validate")
    graph.add_conditional_edges("validate", _after_validate)
    graph.add_edge("preview", END)
    return graph.compile()


def _after_validate(state: VisualState) -> str:
    if state.get("visuals_valid") or int(state.get("validate_attempts") or 0) >= 3:
        return "preview"
    return "shot_planner"


def run_visuals(
    reel: dict[str, Any],
    *,
    chat: Any | None = None,
    budget: VisualBudget | None = None,
    run_budget: RunBudget | None = None,
    variant: int = 0,
    avoid: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return state with ``reel`` (scenes carry ``visual``), ``shots``, ``cost`` and ``preview``.

    The reel is only a proposal: assets are fetched and generated after the user approves.
    """
    graph = build_visuals_graph(chat=chat or get_llm("chat"), budget=budget)
    initial: VisualState = {
        "reel": reel, "validate_attempts": 0, "visited": [], "variant": variant, "avoid": avoid or {},
    }
    if run_budget is None:
        return dict(graph.invoke(initial))
    with budget_scope(run_budget):
        return dict(graph.invoke(initial))
