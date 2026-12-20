"""Query helpers for runs and related rows."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from kural.db.models import (
    LlmCall,
    PostMetric,
    PostRow,
    RenderRow,
    ReportRow,
    Run,
    ScriptRow,
    SourceRow,
)


def get_run(session: Session, run_id: str) -> Run | None:
    return session.get(Run, run_id)


def list_runs(session: Session) -> list[Run]:
    stmt = select(Run).order_by(Run.created_at.desc())
    return list(session.scalars(stmt))


def latest_script(session: Session, run_id: str) -> ScriptRow | None:
    stmt = (
        select(ScriptRow)
        .where(ScriptRow.run_id == run_id)
        .order_by(ScriptRow.version.desc(), ScriptRow.id.desc())
    )
    return session.scalars(stmt).first()


def scripts_for(session: Session, run_id: str) -> list[ScriptRow]:
    stmt = select(ScriptRow).where(ScriptRow.run_id == run_id).order_by(ScriptRow.version.asc())
    return list(session.scalars(stmt))


def renders_for_run(session: Session, run_id: str) -> list[RenderRow]:
    script_ids = [row.id for row in scripts_for(session, run_id)]
    if not script_ids:
        return []
    stmt = select(RenderRow).where(RenderRow.script_id.in_(script_ids))
    return list(session.scalars(stmt))


def posts_for_run(session: Session, run_id: str) -> list[PostRow]:
    render_ids = [row.id for row in renders_for_run(session, run_id)]
    if not render_ids:
        return []
    stmt = select(PostRow).where(PostRow.render_id.in_(render_ids))
    return list(session.scalars(stmt))


def live_metrics() -> Select[PostMetric]:
    """Historical dry-run measurements remain inspectable but never drive live aggregates."""
    return (
        select(PostMetric)
        .join(PostRow, PostMetric.post_id == PostRow.id)
        .where(PostRow.status == "published")
        .order_by(PostMetric.ts.asc())
    )


def sources_for(session: Session, run_id: str) -> list[SourceRow]:
    stmt = select(SourceRow).where(SourceRow.run_id == run_id)
    return list(session.scalars(stmt))


def report_for(session: Session, run_id: str) -> dict[str, Any] | None:
    row = session.get(ReportRow, run_id)
    if row is None:
        return None
    return dict(row.report)


def run_cost(session: Session, run_id: str) -> float:
    stmt = select(func.coalesce(func.sum(LlmCall.cost_usd), 0.0)).where(LlmCall.run_id == run_id)
    value = session.scalar(stmt)
    return float(value or 0.0)


def llm_summary(session: Session, run_id: str) -> dict[str, Any]:
    stmt = select(LlmCall).where(LlmCall.run_id == run_id)
    rows = list(session.scalars(stmt))
    return {
        "calls": len(rows),
        "prompt_tokens": sum(row.prompt_tokens for row in rows),
        "completion_tokens": sum(row.completion_tokens for row in rows),
        "cost_usd": round(sum(row.cost_usd for row in rows), 6),
        "by_node": _by_node(rows),
    }


def _by_node(rows: list[LlmCall]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in rows:
        totals[row.node] = round(totals.get(row.node, 0.0) + row.cost_usd, 6)
    return totals


def set_status(session: Session, run: Run, status: str, error: str | None = None) -> None:
    run.status = status
    if error is not None:
        run.error = error
    run.cost_usd = run_cost(session, run.id)
    session.add(run)


def touch_created(run: Run) -> None:
    if run.created_at is None:
        run.created_at = datetime.now(UTC)
