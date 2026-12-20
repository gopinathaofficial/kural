"""Calendar, slot suggestions, autofill, and publish queue."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from kural.api.contracts import CalendarOut, DeliveryOut, UnscheduleOut
from kural.calendar.balance import pillar_counts
from kural.calendar.service import (
    IST,
    calendar_range,
    delivery_out,
    queue_list,
    reschedule,
    schedule,
    suggest_slots,
    unschedule,
    unscheduled_approved,
)
from kural.config import get_settings
from kural.db.models import PostRow
from kural.db.session import session_scope

router = APIRouter(tags=["calendar"])


class ScheduleBody(BaseModel):
    asset_id: str
    platform: str
    format: str
    at: datetime
    caption_variant: dict[str, Any] | None = None
    account_id: str | None = None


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


@router.get("/calendar", response_model=CalendarOut)
def get_calendar(
    from_: str | None = Query(None, alias="from"),
    to: str | None = None,
    account_id: str | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    now = datetime.now(IST)
    start = _parse(from_, now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))
    end = _parse(to, now)
    settings = get_settings()
    with session_scope() as session:
        posts = calendar_range(session, start, end)
        if account_id:
            posts = [row for row in posts if row.get("account_id") == account_id]
        if mode:
            posts = [row for row in posts if row.get("mode") == mode]
        return {
            "posts": posts,
            "unscheduled": unscheduled_approved(session),
            "balance": pillar_counts(session, start),
            "timezone": "Asia/Kolkata",
            "publish_dry_run": settings.publish_dry_run,
        }


@router.post("/calendar", response_model=DeliveryOut)
def post_calendar(body: ScheduleBody) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        try:
            row = schedule(
                session,
                body.asset_id,
                body.platform,
                body.format,
                body.at,
                body.caption_variant,
                body.account_id,
            )
        except RuntimeError as exc:
            raise HTTPException(400, str(exc)) from exc
        payload = delivery_out(session, row)
        payload["publish_dry_run"] = settings.publish_dry_run
        return payload


@router.get("/calendar/suggest")
def get_suggest(platform: str = "instagram") -> dict[str, Any]:
    with session_scope() as session:
        slots = suggest_slots(session, platform)
    return {
        "platform": platform,
        "slots": [slot.isoformat() for slot in slots],
        "timezone": "Asia/Kolkata",
    }


@router.get("/calendar/{post_id}", response_model=DeliveryOut)
def get_calendar_post(post_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(PostRow, post_id)
        if row is None:
            raise HTTPException(404, "post not found")
        return delivery_out(session, row)


@router.patch("/calendar/{post_id}", response_model=DeliveryOut)
def patch_calendar(post_id: str, body: MoveBody) -> dict[str, Any]:
    with session_scope() as session:
        try:
            row = reschedule(session, post_id, body.at)
        except RuntimeError as exc:
            raise HTTPException(404, str(exc)) from exc
        return delivery_out(session, row)


@router.delete("/calendar/{post_id}", response_model=UnscheduleOut)
def delete_calendar(post_id: str) -> dict[str, str]:
    with session_scope() as session:
        try:
            unschedule(session, post_id)
        except RuntimeError as exc:
            raise HTTPException(404, str(exc)) from exc
    return {"status": "unscheduled", "id": post_id}


@router.post("/calendar/autofill")
def post_autofill(body: AutofillBody) -> dict[str, Any]:
    raise HTTPException(409, "Review each draft and delivery time before scheduling.")


@router.get("/queue", response_model=list[DeliveryOut])
def get_queue(status: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        return queue_list(session, status)


@router.post("/posts/{post_id}/retry")
@router.post("/posts/{post_id}/publish-now")
async def retry_post(post_id: str) -> dict[str, Any]:
    with session_scope() as session:
        post = session.get(PostRow, post_id)
        if post is None:
            raise HTTPException(404, "post not found")
        raise HTTPException(409, "This delivery lacks a reviewed snapshot. No post was sent.")
