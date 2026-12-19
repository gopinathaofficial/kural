"""Pillar counts per week for the calendar meter."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import Asset, PostRow, Project

IST = ZoneInfo("Asia/Kolkata")


def pillar_counts(
    session: Session, week_start: datetime, platform: str | None = None
) -> dict[str, Any]:
    start = week_start if week_start.tzinfo else week_start.replace(tzinfo=IST)
    end = start + timedelta(days=7)
    stmt = select(PostRow).where(
        PostRow.scheduled_at.is_not(None),
        PostRow.scheduled_at >= start,
        PostRow.scheduled_at < end,
    )
    if platform:
        stmt = stmt.where(PostRow.platform == platform)
    counts: Counter[str] = Counter()
    by_platform: dict[str, Counter[str]] = {}
    for post in session.scalars(stmt):
        pillar = "unknown"
        if post.asset_id:
            asset = session.get(Asset, post.asset_id)
            if asset is not None:
                project = session.get(Project, asset.project_id)
                if project is not None and project.pillar:
                    pillar = project.pillar
        counts[pillar] += 1
        by_platform.setdefault(post.platform, Counter())[pillar] += 1
    return {
        "week_start": start.isoformat(),
        "counts": dict(counts),
        "by_platform": {key: dict(value) for key, value in by_platform.items()},
    }
