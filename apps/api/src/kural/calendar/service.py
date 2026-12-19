"""Schedule, reschedule, slot suggestions, and weekly autofill."""

from __future__ import annotations

from datetime import datetime, timedelta
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Asset, PostMetric, PostRow, Project
from kural.publish.service import KIND_FORMAT

IST = ZoneInfo("Asia/Kolkata")

DEFAULT_SLOTS: dict[str, list[tuple[int, int, tuple[int, ...] | None]]] = {
    # (hour, minute, weekdays or None for every day)
    "instagram": [(19, 0, None), (13, 0, None), (21, 30, None)],
    "x": [(9, 30, None), (18, 30, None)],
    "linkedin": [(8, 30, (1, 2, 3)), (12, 30, (1, 2, 3))],
    "youtube": [(18, 0, None)],
}


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=IST)
    return value


def default_slots(platform: str, days: int = 14, now: datetime | None = None) -> list[datetime]:
    stamp = _aware(now or datetime.now(IST)).astimezone(IST)
    spec = DEFAULT_SLOTS.get(platform, DEFAULT_SLOTS["instagram"])
    slots: list[datetime] = []
    for day_offset in range(days):
        day = (stamp + timedelta(days=day_offset)).date()
        weekday = day.weekday()
        for hour, minute, allowed in spec:
            if allowed is not None and weekday not in allowed:
                continue
            slot = datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)
            if slot > stamp:
                slots.append(slot)
    return slots


def suggest_slots(
    session: Session | None, platform: str, days: int = 14, now: datetime | None = None
) -> list[datetime]:
    stamp = now or datetime.now(IST)
    if session is None:
        return default_slots(platform, days, stamp)
    metrics = list(session.scalars(select(PostMetric)).all())
    posts_with_metrics = {row.post_id for row in metrics}
    if len(posts_with_metrics) < 10:
        return default_slots(platform, days, stamp)
    buckets: dict[tuple[int, int], list[float]] = {}
    for metric in metrics:
        post = session.get(PostRow, metric.post_id)
        if post is None or post.platform != platform or post.scheduled_at is None:
            continue
        local = _aware(post.scheduled_at).astimezone(IST)
        followers = 1.0
        raw = metric.raw or {}
        if isinstance(raw, dict) and raw.get("followers"):
            raw_followers = raw["followers"]
            if isinstance(raw_followers, (int, float, str)):
                followers = max(float(raw_followers), 1.0)
        score = float(metric.reach or 0) / followers
        buckets.setdefault((local.weekday(), local.hour), []).append(score)
    if not buckets:
        return default_slots(platform, days, stamp)
    ranked = sorted(buckets.items(), key=lambda item: median(item[1]), reverse=True)[:3]
    wanted = {(weekday, hour) for (weekday, hour), _scores in ranked}
    slots: list[datetime] = []
    local_now = _aware(stamp).astimezone(IST)
    for day_offset in range(days):
        day = (local_now + timedelta(days=day_offset)).date()
        for weekday, hour in wanted:
            if day.weekday() != weekday:
                continue
            slot = datetime(day.year, day.month, day.day, hour, 0, tzinfo=IST)
            if slot > local_now:
                slots.append(slot)
    return sorted(slots) or default_slots(platform, days, stamp)


def schedule(
    session: Session,
    asset_id: str,
    platform: str,
    fmt: str,
    at: datetime,
    caption_variant: dict[str, Any] | None = None,
) -> PostRow:
    asset = session.get(Asset, asset_id)
    if asset is None:
        raise RuntimeError("asset not found")
    when = _aware(at)
    row = PostRow(
        id=str(ULID()),
        render_id=f"{asset_id}:{fmt}"[:64],
        platform=platform,
        status="scheduled",
        scheduled_at=when,
        asset_id=asset.id,
        asset_version=asset.current_version,
        format=fmt,
        caption=caption_variant or {},
        captions=caption_variant or {},
        attempts=0,
    )
    asset.status = "scheduled"
    session.add(row)
    session.add(asset)
    session.flush()
    return row


def reschedule(session: Session, post_id: str, at: datetime) -> PostRow:
    row = session.get(PostRow, post_id)
    if row is None:
        raise RuntimeError("post not found")
    row.scheduled_at = _aware(at)
    row.status = "scheduled"
    session.add(row)
    session.flush()
    return row


def unschedule(session: Session, post_id: str) -> None:
    row = session.get(PostRow, post_id)
    if row is None:
        raise RuntimeError("post not found")
    if row.asset_id:
        asset = session.get(Asset, row.asset_id)
        if asset is not None and asset.status == "scheduled":
            asset.status = "approved"
            session.add(asset)
    session.delete(row)
    session.flush()


def autofill_plan(
    assets: list[dict[str, Any]],
    existing: list[dict[str, Any]],
    week_start: datetime,
    slots_by_platform: dict[str, list[datetime]],
) -> list[dict[str, Any]]:
    """Place approved assets into slots with pillar and per-day limits."""
    start = _aware(week_start).astimezone(IST)
    end = start + timedelta(days=7)
    placed: list[dict[str, Any]] = []
    pillar_week: dict[tuple[str, str], int] = {}
    reels_day: dict[tuple[str, str], int] = {}
    x_day: dict[str, int] = {}
    occupied: set[str] = set()

    for post in existing:
        when = post.get("scheduled_at")
        if not isinstance(when, datetime):
            continue
        local = _aware(when).astimezone(IST)
        if not (start <= local < end):
            continue
        platform = str(post.get("platform") or "")
        pillar = str(post.get("pillar") or "unknown")
        pillar_week[(platform, pillar)] = pillar_week.get((platform, pillar), 0) + 1
        day = local.date().isoformat()
        if post.get("format") == "reel" or post.get("kind") == "reel":
            reels_day[(platform, day)] = reels_day.get((platform, day), 0) + 1
        if platform == "x":
            x_day[day] = x_day.get(day, 0) + 1
        occupied.add(f"{platform}:{local.isoformat()}")

    for asset in assets:
        kind = str(asset.get("kind") or "")
        platform, fmt = KIND_FORMAT.get(kind, ("instagram", "image"))
        if asset.get("platform"):
            platform = str(asset["platform"])
        if asset.get("format"):
            fmt = str(asset["format"])
        pillar = str(asset.get("pillar") or "unknown")
        if pillar_week.get((platform, pillar), 0) >= 2:
            continue
        slots = slots_by_platform.get(platform) or default_slots(platform, 7, start)
        chosen: datetime | None = None
        for slot in slots:
            local = _aware(slot).astimezone(IST)
            if not (start <= local < end):
                continue
            day = local.date().isoformat()
            key = f"{platform}:{local.isoformat()}"
            if key in occupied:
                continue
            if fmt == "reel" and reels_day.get((platform, day), 0) >= 1:
                continue
            if platform == "x" and x_day.get(day, 0) >= 2:
                continue
            chosen = local
            break
        if chosen is None:
            continue
        day = chosen.date().isoformat()
        occupied.add(f"{platform}:{chosen.isoformat()}")
        pillar_week[(platform, pillar)] = pillar_week.get((platform, pillar), 0) + 1
        if fmt == "reel":
            reels_day[(platform, day)] = reels_day.get((platform, day), 0) + 1
        if platform == "x":
            x_day[day] = x_day.get(day, 0) + 1
        placed.append(
            {
                "asset_id": asset["id"],
                "platform": platform,
                "format": fmt,
                "at": chosen,
                "pillar": pillar,
            }
        )
    return placed


def autofill(session: Session, week_start: datetime) -> list[PostRow]:
    start = _aware(week_start).astimezone(IST)
    assets = list(session.scalars(select(Asset).where(Asset.status == "approved")).all())
    scheduled_ids = {
        row.asset_id
        for row in session.scalars(select(PostRow).where(PostRow.asset_id.is_not(None))).all()
        if row.status in {"scheduled", "publishing", "published", "dry_run_published"}
    }
    payload = []
    for asset in assets:
        if asset.id in scheduled_ids:
            continue
        project = session.get(Project, asset.project_id)
        payload.append(
            {
                "id": asset.id,
                "kind": asset.kind,
                "pillar": project.pillar if project is not None else None,
            }
        )
    existing = []
    for post in session.scalars(select(PostRow)).all():
        pillar = None
        kind = None
        if post.asset_id:
            asset_row = session.get(Asset, post.asset_id)
            if asset_row is not None:
                kind = asset_row.kind
                project = session.get(Project, asset_row.project_id)
                pillar = project.pillar if project is not None else None
        existing.append(
            {
                "platform": post.platform,
                "format": post.format,
                "kind": kind,
                "pillar": pillar,
                "scheduled_at": post.scheduled_at,
            }
        )
    platforms = {KIND_FORMAT.get(str(item["kind"]), ("instagram", "image"))[0] for item in payload}
    slots = {platform: suggest_slots(session, platform, 7, start) for platform in platforms}
    plan = autofill_plan(payload, existing, start, slots)
    rows: list[PostRow] = []
    for item in plan:
        rows.append(
            schedule(
                session,
                str(item["asset_id"]),
                str(item["platform"]),
                str(item["format"]),
                item["at"],
            )
        )
    return rows


def calendar_range(session: Session, start: datetime, end: datetime) -> list[dict[str, Any]]:
    stmt = select(PostRow).where(
        PostRow.scheduled_at.is_not(None),
        PostRow.scheduled_at >= start,
        PostRow.scheduled_at <= end,
    )
    out: list[dict[str, Any]] = []
    for post in session.scalars(stmt):
        thumb = None
        title = ""
        pillar = None
        if post.asset_id:
            asset = session.get(Asset, post.asset_id)
            if asset is not None:
                title = asset.title
                project = session.get(Project, asset.project_id)
                pillar = project.pillar if project is not None else None
                thumb = f"/api/files/posts/{asset.id}/v{asset.current_version}/slide-01.png"
        out.append(
            {
                "id": post.id,
                "platform": post.platform,
                "format": post.format,
                "status": post.status,
                "scheduled_at": post.scheduled_at.isoformat() if post.scheduled_at else None,
                "asset_id": post.asset_id,
                "title": title,
                "pillar": pillar,
                "thumbnail": thumb,
                "url": post.url,
                "error": post.error,
            }
        )
    return out


def queue_list(session: Session, status: str | None = None) -> list[dict[str, Any]]:
    stmt = select(PostRow).order_by(PostRow.scheduled_at.desc().nullslast())
    if status:
        stmt = stmt.where(PostRow.status == status)
    rows = []
    for post in session.scalars(stmt):
        rows.append(
            {
                "id": post.id,
                "platform": post.platform,
                "format": post.format,
                "status": post.status,
                "scheduled_at": post.scheduled_at.isoformat() if post.scheduled_at else None,
                "attempts": post.attempts,
                "error": post.error,
                "url": post.url,
                "external_id": post.external_id,
                "asset_id": post.asset_id,
            }
        )
    return rows


def unscheduled_approved(session: Session) -> list[dict[str, Any]]:
    scheduled = {
        row.asset_id
        for row in session.scalars(select(PostRow).where(PostRow.asset_id.is_not(None))).all()
        if row.status in {"scheduled", "publishing"}
    }
    out = []
    for asset in session.scalars(select(Asset).where(Asset.status == "approved")):
        if asset.id in scheduled:
            continue
        project = session.get(Project, asset.project_id)
        out.append(
            {
                "id": asset.id,
                "title": asset.title,
                "kind": asset.kind,
                "pillar": project.pillar if project is not None else None,
            }
        )
    return out
