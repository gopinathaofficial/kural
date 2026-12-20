"""Idea, trend item, and notification persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Idea, Notification, TrendItem


def new_id() -> str:
    return str(ULID())


def _idea_source(item: object) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {"id": None, "source_type": "web", "url": "", "title": str(item)}
    return {
        "id": item.get("id"),
        "source_type": str(item.get("source_type") or "web"),
        "url": str(item.get("url") or ""),
        "title": str(item.get("title") or ""),
    }


def idea_out(row: Idea) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "summary": row.summary,
        "pillar": row.pillar,
        "status": row.status,
        "score": row.score or {},
        "sources": [_idea_source(item) for item in (row.sources or [])],
        "kind": row.kind,
        "detected_at": row.detected_at.isoformat() if row.detected_at else None,
        "position": row.position,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def trend_out(row: TrendItem) -> dict[str, Any]:
    return {
        "id": row.id,
        "source_type": row.source_type,
        "external_id": row.external_id,
        "url": row.url,
        "title": row.title,
        "text": row.text,
        "author": row.author,
        "published_at": row.published_at.isoformat() if row.published_at else None,
        "engagement": row.engagement or {},
        "pillar_guess": row.pillar_guess,
        "idea_id": row.idea_id,
        "seen_at": row.seen_at.isoformat() if row.seen_at else None,
    }


def list_ideas(session: Session, *, status: str | None, pillar: str | None) -> list[Idea]:
    stmt = select(Idea)
    if status:
        stmt = stmt.where(Idea.status == status)
    if pillar:
        stmt = stmt.where(Idea.pillar == pillar)
    stmt = stmt.order_by(Idea.status, Idea.position, Idea.created_at)
    return list(session.scalars(stmt))


def notify(session: Session, title: str, body: str = "", link: str | None = "/ideas") -> None:
    session.add(
        Notification(
            id=new_id(),
            level="info",
            title=title,
            body=body,
            link=link,
        )
    )


def utcnow() -> datetime:
    return datetime.now(UTC)
