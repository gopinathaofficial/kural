"""Notification list and mark-read."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from kural.db.models import Notification
from kural.db.session import session_scope

router = APIRouter(tags=["notifications"])


def _serialize(row: Notification) -> dict[str, Any]:
    return {
        "id": row.id,
        "level": row.level,
        "title": row.title,
        "body": row.body,
        "link": row.link,
        "read": row.read,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.get("/notifications")
def list_notifications() -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.scalars(select(Notification).order_by(Notification.created_at.desc())).all()
        return [_serialize(row) for row in rows]


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Notification, notification_id)
        if row is None:
            raise HTTPException(404, "notification not found")
        row.read = True
        session.flush()
        return _serialize(row)
