"""Synthesizer node: compress notes into a ResearchReport."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import Brief, KeyFact, ResearchReport, ResearchState
from kural.llm.budget import BudgetExceeded, current_budget
from kural.llm.client import StructuredOutputError, structured


def make_synthesizer(chat: Any) -> Callable[[ResearchState], dict[str, Any]]:
    def synthesizer(state: ResearchState) -> dict[str, Any]:
        budget = current_budget()
        report: ResearchReport
        if budget is not None and not budget.can_llm():
            report = fallback_report(state)
        else:
            brief = Brief.model_validate(state.get("brief") or {"topic": state.get("topic") or ""})
            prompt = render_prompt(
                "synthesizer.j2",
                topic=brief.topic,
                brief=brief.model_dump(),
                notes=state.get("notes") or [],
                sources=state.get("sources") or [],
            )
            try:
                report = structured(
                    chat,
                    ResearchReport,
                    [HumanMessage(content=prompt)],
                    node="synthesizer",
                )
            except (BudgetExceeded, StructuredOutputError):
                report = fallback_report(state)
        report = repair_report(report, state)
        snapshot = budget.snapshot() if budget is not None else {}
        return {"report": report.model_dump(), "budget_used": snapshot, "visited": ["synthesizer"]}

    return synthesizer


def fallback_report(state: ResearchState) -> ResearchReport:
    topic = str(state.get("topic") or "this topic")
    facts: list[KeyFact] = []
    for note in state.get("notes") or []:
        source_id = str(note.get("source_id") or "")
        claim = str(note.get("claim") or "").strip()
        if claim and source_id:
            facts.append(KeyFact(claim=claim, source_ids=[source_id], support="weak"))
        if len(facts) >= 6:
            break
    summary = (
        f"Research on {topic} stopped early and used the notes collected so far."
        if facts
        else f"Research on {topic} stopped before sources were collected."
    )
    return ResearchReport(summary=summary, key_facts=facts, open_gaps=[])


def repair_report(report: ResearchReport, state: ResearchState) -> ResearchReport:
    """Drop facts that cannot be tied to a stored source id."""
    known = {str(source.get("id")) for source in state.get("sources") or [] if source.get("id")}
    if not known:
        known = {
            str(note.get("source_id")) for note in state.get("notes") or [] if note.get("source_id")
        }
    notes = list(state.get("notes") or [])
    repaired: list[KeyFact] = []
    for fact in report.key_facts:
        ids = [sid for sid in fact.source_ids if sid in known]
        if not ids:
            # Recover only from a stored note for the same claim. Never borrow another source.
            ids = [
                str(note.get("source_id"))
                for note in notes
                if str(note.get("claim") or "") == fact.claim
                and str(note.get("source_id") or "") in known
            ]
        if not ids:
            repaired.append(fact.model_copy(update={"source_ids": [], "support": "unsupported"}))
            continue
        repaired.append(fact.model_copy(update={"source_ids": ids}))
    return report.model_copy(update={"key_facts": repaired})
