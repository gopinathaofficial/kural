"""Calendar, slot suggestions, autofill, and publish queue."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from kural.calendar.balance import pillar_counts
from kural.calendar.service import (
    IST,
    autofill,
    calendar_range,
    queue_list,
    reschedule,
    schedule,
    suggest_slots,
    unschedule,
    unscheduled_approved,
)
from kural.db.models import PostRow
from kural.db.session import session_scope
from kural.publish.service import publish_due, publish_request, request_for_asset

router = APIRouter(tags=["calendar"])


class ScheduleBody(BaseModel):
    asset_id: str
    platform: str
    format: str
    at: datetime
    caption_variant: dict[str, Any] | None = None


class MoveBody(BaseModel):
    at: datetime


class AutofillBody(BaseModel):
    week_start: datetime


def _parse(value: str | None, fallback: datetime) -> datetime:
    if not value:
        return fallback
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    return parsed


@router.get("/calendar")
def get_calendar(
    from_: str | None = Query(None, alias="from"), to: str | None = None
) -> dict[str, Any]:
    now = datetime.now(IST)
    start = _parse(from_, now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))
    end = _parse(to, now)
    with session_scope() as session:
        return {
            "posts": calendar_range(session, start, end),
            "unscheduled": unscheduled_approved(session),
            "balance": pillar_counts(session, start),
            "timezone": "Asia/Kolkata",
        }


@router.post("/calendar")
def post_calendar(body: ScheduleBody) -> dict[str, Any]:
    with session_scope() as session:
        try:
            row = schedule(
                session, body.asset_id, body.platform, body.format, body.at, body.caption_variant
            )
        except RuntimeError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {
            "id": row.id,
            "status": row.status,
            "scheduled_at": row.scheduled_at.isoformat() if row.scheduled_at else None,
        }


@router.patch("/calendar/{post_id}")
def patch_calendar(post_id: str, body: MoveBody) -> dict[str, Any]:
    with session_scope() as session:
        try:
            row = reschedule(session, post_id, body.at)
        except RuntimeError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {
            "id": row.id,
            "scheduled_at": row.scheduled_at.isoformat() if row.scheduled_at else None,
        }


@router.delete("/calendar/{post_id}")
def delete_calendar(post_id: str) -> dict[str, str]:
    with session_scope() as session:
        try:
            unschedule(session, post_id)
        except RuntimeError as exc:
            raise HTTPException(404, str(exc)) from exc
    return {"status": "unscheduled", "id": post_id}


@router.get("/calendar/suggest")
def get_suggest(platform: str = "instagram") -> dict[str, Any]:
    with session_scope() as session:
        slots = suggest_slots(session, platform)
    return {
        "platform": platform,
        "slots": [slot.isoformat() for slot in slots],
        "timezone": "Asia/Kolkata",
    }


@router.post("/calendar/autofill")
def post_autofill(body: AutofillBody) -> dict[str, Any]:
    with session_scope() as session:
        rows = autofill(session, body.week_start)
        return {"scheduled": [row.id for row in rows]}


@router.get("/queue")
def get_queue(status: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        return queue_list(session, status)


@router.post("/posts/{post_id}/retry")
async def retry_post(post_id: str) -> dict[str, Any]:
    with session_scope() as session:
        post = session.get(PostRow, post_id)
        if post is None:
            raise HTTPException(404, "post not found")
        post.status = "scheduled"
        post.attempts = 0
        session.add(post)
        session.flush()
        await publish_due(session)
        return {"id": post.id, "status": post.status, "error": post.error}


@router.post("/posts/{post_id}/publish-now")
async def publish_now(post_id: str) -> dict[str, Any]:
    from kural.db.models import Asset

    with session_scope() as session:
        post = session.get(PostRow, post_id)
        if post is None:
            raise HTTPException(404, "post not found")
        if post.asset_id:
            asset = session.get(Asset, post.asset_id)
            if asset is None:
                raise HTTPException(400, "asset missing")
            req = request_for_asset(
                session,
                asset,
                post.platform,
                post.format or "image",
                caption=post.caption if isinstance(post.caption, dict) else None,
            )
            row = await publish_request(session, req, post=post)
            return {
                "id": row.id,
                "status": row.status,
                "url": row.url,
                "error": row.error,
                "external_id": row.external_id,
            }
        post.status = "scheduled"
        post.scheduled_at = datetime.now(IST)
        session.add(post)
        await publish_due(session)
        return {"id": post.id, "status": post.status}
