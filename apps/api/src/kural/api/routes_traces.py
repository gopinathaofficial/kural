"""Read-only access to traces and the audit history."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from kural.config import get_settings
from kural.db.models import AuditEvent
from kural.db.session import session_scope
from kural.telemetry import query

router = APIRouter(tags=["traces"])


class TraceOut(BaseModel):
    trace_id: str
    name: str
    actor: str
    started_at: datetime
    steps: int
    errors: int
    ms: int
    run_id: str | None = None


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    span_id: str
    parent_id: str | None
    service: str
    kind: str
    name: str
    actor: str
    run_id: str | None
    status: str
    error: str | None
    started_at: datetime
    ms: int
    attrs: dict[str, Any]


class TraceDetailOut(BaseModel):
    trace_id: str
    summary: str
    steps: list[StepOut]


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    at: datetime
    trace_id: str | None
    actor: str
    action: str
    target: str
    outcome: str
    detail: dict[str, Any]


@router.get("/traces", response_model=list[TraceOut])
def list_traces(
    q: str = "",
    status: str = "",
    run_id: str = "",
    views: bool = False,
    limit: int = Query(30, ge=1, le=200),
) -> list[dict[str, Any]]:
    with session_scope() as session:
        return query.search_traces(
            session, q, status=status, run_id=run_id, views=views, limit=limit
        )


@router.get("/traces/text", response_class=PlainTextResponse)
def trace_text(file: str) -> str:
    """The full text behind a shortened prompt, reply or page."""
    root = (Path(get_settings().data_dir) / "traces").resolve()
    target = (Path(get_settings().data_dir) / file).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404, "That text has expired or doesn't exist.")
    return target.read_text(encoding="utf-8")


@router.get("/traces/{trace_id}", response_model=TraceDetailOut)
def trace_detail(trace_id: str) -> TraceDetailOut:
    with session_scope() as session:
        spans = query.get_trace(session, trace_id)
        if not spans:
            raise HTTPException(404, "No such trace.")
        return TraceDetailOut(trace_id=trace_id, summary=query.summarize(spans),
                              steps=[StepOut.model_validate(item) for item in spans])


@router.get("/audit", response_model=list[AuditOut])
def audit_history(
    q: str = "", before: str = "", limit: int = Query(50, ge=1, le=200)
) -> list[AuditOut]:
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)
    if q:
        stmt = stmt.where(AuditEvent.action.ilike(f"%{q}%") | AuditEvent.target.ilike(f"%{q}%"))
    if before:
        stmt = stmt.where(AuditEvent.id < before)
    with session_scope() as session:
        return [AuditOut.model_validate(row) for row in session.scalars(stmt)]
