"""Analytics overview, post series, insights, and sync trigger."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from kural.analytics.insights import generate_insights, latest_insights
from kural.analytics.sync import sync_due
from kural.db.models import PostFeature, PostMetric, PostRow
from kural.db.session import session_scope

router = APIRouter(tags=["analytics"])


@router.get("/analytics/overview")
def overview(range: str = "28d") -> dict[str, Any]:
    days = int(range[:-1]) if range.endswith("d") and range[:-1].isdigit() else 28
    cutoff = datetime.now(UTC) - timedelta(days=days)
    with session_scope() as session:
        latest: dict[str, PostMetric] = {}
        series: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        by_platform: dict[str, dict[str, int]] = defaultdict(
            lambda: {"views": 0, "reach": 0, "posts": 0}
        )
        for metric in session.scalars(select(PostMetric).order_by(PostMetric.ts.asc())):
            latest[metric.post_id] = metric
            day = (metric.ts or datetime.now(UTC)).date().isoformat()
            post = session.get(PostRow, metric.post_id)
            platform = post.platform if post is not None else "unknown"
            series[day][platform] += int(metric.views or 0)
        totals = {"views": 0, "reach": 0, "likes": 0, "comments": 0, "posts": 0}
        heatmap: dict[str, int] = defaultdict(int)
        by_pillar: dict[str, int] = defaultdict(int)
        for post_id, metric in latest.items():
            ts = metric.ts or datetime.now(UTC)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
            if ts < cutoff:
                continue
            post = session.get(PostRow, post_id)
            totals["views"] += int(metric.views or 0)
            totals["reach"] += int(metric.reach or 0)
            totals["likes"] += int(metric.likes or 0)
            totals["comments"] += int(metric.comments or 0)
            totals["posts"] += 1
            if post is not None:
                by_platform[post.platform]["views"] += int(metric.views or 0)
                by_platform[post.platform]["reach"] += int(metric.reach or 0)
                by_platform[post.platform]["posts"] += 1
            feature = session.get(PostFeature, post_id)
            if feature:
                by_pillar[str(feature.pillar or "unknown")] += int(metric.views or 0)
                if feature.weekday is not None and feature.hour is not None:
                    heatmap[f"{feature.weekday}:{feature.hour}"] += int(metric.views or 0)
        engagement = 0.0
        if totals["reach"]:
            engagement = (totals["likes"] + totals["comments"]) / totals["reach"]
        return {
            "range": range,
            "totals": {**totals, "engagement_rate": engagement, "followers_gained": None},
            "series": [{"day": day, **platforms} for day, platforms in sorted(series.items())],
            "by_platform": dict(by_platform),
            "by_pillar": dict(by_pillar),
            "heatmap": dict(heatmap),
        }


@router.get("/analytics/posts")
def analytics_posts(sort: str = "views", limit: int = 50) -> list[dict[str, Any]]:
    with session_scope() as session:
        latest: dict[str, PostMetric] = {}
        for metric in session.scalars(select(PostMetric).order_by(PostMetric.ts.asc())):
            latest[metric.post_id] = metric
        rows = []
        for post_id, metric in latest.items():
            post = session.get(PostRow, post_id)
            rows.append(
                {
                    "id": post_id,
                    "platform": post.platform if post else "",
                    "views": metric.views,
                    "reach": metric.reach,
                    "likes": metric.likes,
                    "url": post.url if post else None,
                }
            )
        reverse = True
        key = sort if sort in {"views", "reach", "likes"} else "views"

        def _metric(item: dict[str, Any]) -> int:
            value = item.get(key) or 0
            return int(value) if isinstance(value, (int, float, str)) else 0

        rows.sort(key=_metric, reverse=reverse)
        return rows[:limit]


@router.get("/analytics/posts/{post_id}")
def analytics_post(post_id: str) -> dict[str, Any]:
    with session_scope() as session:
        post = session.get(PostRow, post_id)
        if post is None:
            raise HTTPException(404, "post not found")
        metrics = session.scalars(
            select(PostMetric).where(PostMetric.post_id == post_id).order_by(PostMetric.ts.asc())
        ).all()
        retention = None
        series = []
        for metric in metrics:
            series.append(
                {
                    "ts": metric.ts.isoformat() if metric.ts else None,
                    "views": metric.views,
                    "reach": metric.reach,
                    "likes": metric.likes,
                }
            )
            if metric.retention:
                retention = metric.retention
        return {"id": post_id, "platform": post.platform, "series": series, "retention": retention}


@router.get("/analytics/insights/latest")
def insights_latest() -> dict[str, Any]:
    payload = latest_insights()
    return payload or {"summary": "", "wins": [], "losses": [], "recommendations": []}


@router.post("/analytics/sync")
async def analytics_sync() -> dict[str, Any]:
    with session_scope() as session:
        count = await sync_due(session)
    return {"synced": count}


@router.post("/analytics/insights")
def analytics_insights() -> dict[str, Any]:
    with session_scope() as session:
        report = generate_insights(session)
        return report.model_dump()
