"""Fact checker: mark key facts supported, weak, or unsupported."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import FactCheckResult, KeyFact, ResearchReport, ResearchState
from kural.llm.budget import BudgetExceeded, current_budget
from kural.llm.client import StructuredOutputError, structured


def make_fact_checker(reasoner: Any) -> Callable[[ResearchState], dict[str, Any]]:
    def fact_checker(state: ResearchState) -> dict[str, Any]:
        report = ResearchReport.model_validate(state.get("report") or {"summary": ""})
        budget = current_budget()
        if report.key_facts and (budget is None or budget.can_llm()):
            prompt = render_prompt(
                "fact_checker.j2",
                key_facts=[
                    {
                        "index": index,
                        "claim": fact.claim,
                        "source_ids": fact.source_ids,
                    }
                    for index, fact in enumerate(report.key_facts)
                ],
                evidence=[
                    {
                        "source_id": note.get("source_id"),
                        "evidence_quote": note.get("evidence_quote"),
                    }
                    for note in state.get("notes") or []
                ],
            )
            try:
                checked = structured(
                    reasoner,
                    FactCheckResult,
                    [HumanMessage(content=prompt)],
                    node="fact_checker",
                )
                report = _apply(report, checked)
            except (BudgetExceeded, StructuredOutputError):
                report = _mark_weak(report)
        elif report.key_facts:
            report = _mark_weak(report)
        report = _drop_unsupported(report)
        snapshot = budget.snapshot() if budget is not None else state.get("budget_used") or {}
        return {"report": report.model_dump(), "budget_used": snapshot, "visited": ["fact_checker"]}

    return fact_checker


def _apply(report: ResearchReport, checked: FactCheckResult) -> ResearchReport:
    by_index = {item.index: item.support for item in checked.verdicts}
    facts: list[KeyFact] = []
    for index, fact in enumerate(report.key_facts):
        support = by_index.get(index, "weak")
        facts.append(fact.model_copy(update={"support": support}))
    return report.model_copy(update={"key_facts": facts})


def _mark_weak(report: ResearchReport) -> ResearchReport:
    facts = [
        fact.model_copy(update={"support": fact.support or "weak"}) for fact in report.key_facts
    ]
    return report.model_copy(update={"key_facts": facts})


def _drop_unsupported(report: ResearchReport) -> ResearchReport:
    kept = [fact for fact in report.key_facts if fact.support != "unsupported" and fact.source_ids]
    return report.model_copy(update={"key_facts": kept})
