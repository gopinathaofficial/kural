"""Pull platform metrics into post_metrics, with browser fallbacks."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import Settings, get_settings
from kural.db.models import PostMetric, PostRow
from kural.publish.accounts import account_token
from kural.publish.instagram import GRAPH

log = logging.getLogger("kural.analytics")

IG_REEL_METRICS = (
    "reach,likes,comments,shares,saved,views,ig_reels_avg_watch_time,ig_reels_video_view_total_time"
)
IG_IMAGE_METRICS = "reach,likes,comments,shares,saved,views"
X_TWEETS_LOOKUP = "https://api.x.com/2/tweets"


def _browser_metrics(platform: str, url: str) -> dict[str, Any] | None:
    module_name = f"kural.browser.extractors.{platform}"
    try:
        module = __import__(module_name, fromlist=["extract_metrics"])
    except Exception:
        log.warning("browser extractor %s is not available; skipping fallback", module_name)
        return None
    extract = getattr(module, "extract_metrics", None) or getattr(module, "metrics", None)
    if extract is None:
        log.warning("browser extractor %s has no metrics helper", module_name)
        return None
    try:
        result = extract(url)
        return result if isinstance(result, dict) else None
    except Exception as exc:
        log.warning("browser extractor %s failed: %s", module_name, exc)
        return None


async def sync_metrics(
    session: Session,
    post: PostRow,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
    fixtures: dict[str, Any] | None = None,
) -> PostMetric:
    cfg = settings or get_settings()
    payload: dict[str, Any] = {}
    if fixtures is not None:
        payload = fixtures
    elif cfg.fake_social:
        payload = {"views": 10, "reach": 8, "likes": 2, "comments": 1, "shares": 0, "saves": 0}
    elif post.platform == "instagram":
        payload = await _instagram(session, post, client)
    elif post.platform == "youtube":
        payload = _youtube(session, post, cfg)
    elif post.platform == "x":
        payload = await _x(session, post, client)
    elif post.platform == "linkedin":
        payload = _linkedin(post)
    row = PostMetric(
        id=str(ULID()),
        post_id=post.id,
        ts=datetime.now(UTC),
        views=int(payload.get("views") or 0),
        reach=int(payload.get("reach") or 0),
        likes=int(payload.get("likes") or 0),
        comments=int(payload.get("comments") or 0),
        shares=int(payload.get("shares") or payload.get("reposts") or 0),
        saves=int(payload.get("saves") or payload.get("saved") or 0),
        avg_view_s=_float(payload.get("avg_view_s") or payload.get("averageViewDuration")),
        watch_time_s=_float(payload.get("watch_time_s") or payload.get("watch_time")),
        retention=payload.get("retention") if isinstance(payload.get("retention"), dict) else None,
        raw=payload,
    )
    session.add(row)
    session.flush()
    return row


def _float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def _instagram(
    session: Session, post: PostRow, client: httpx.AsyncClient | None
) -> dict[str, Any]:
    token = account_token(session, "instagram") or {}
    access = str(token.get("token") or "")
    media_id = post.external_id or ""
    metrics = IG_REEL_METRICS if post.format in {"reel", "story"} else IG_IMAGE_METRICS
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        resp = await http.get(
            f"{GRAPH}/{media_id}/insights",
            params={"metric": metrics, "access_token": access},
        )
        if resp.status_code >= 400:
            return {"warning": resp.text, "views": 0}
        data = resp.json().get("data") or []
        out: dict[str, Any] = {"raw_insights": data}
        for item in data:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            values = item.get("values") or []
            value = 0
            if values and isinstance(values[0], dict):
                value = values[0].get("value") or 0
            if name in {"saved", "saves"}:
                out["saves"] = value
            elif name == "ig_reels_avg_watch_time":
                out["avg_view_s"] = value
            elif name == "ig_reels_video_view_total_time":
                out["watch_time_s"] = value
            else:
                out[name] = value
        return out
    finally:
        if own:
            await http.aclose()


def _youtube(session: Session, post: PostRow, settings: Settings) -> dict[str, Any]:
    token = account_token(session, "youtube")
    if not token or not post.external_id:
        return {}
    try:
        from googleapiclient.discovery import build

        from kural.publish.youtube import credentials_from_token

        creds = credentials_from_token(token, settings)
        analytics = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        end = datetime.now(UTC).date()
        start = end - timedelta(days=28)
        report = (
            analytics.reports()
            .query(
                ids="channel==MINE",
                metrics="views,averageViewDuration,averageViewPercentage,likes,comments,shares",
                dimensions="video",
                filters=f"video=={post.external_id}",
                startDate=start.isoformat(),
                endDate=end.isoformat(),
            )
            .execute()
        )
        rows = report.get("rows") or []
        payload: dict[str, Any] = {"report": report}
        if rows:
            payload.update(
                {
                    "views": rows[0][1],
                    "avg_view_s": rows[0][2],
                    "likes": rows[0][4],
                    "comments": rows[0][5],
                    "shares": rows[0][6],
                }
            )
        retention = (
            analytics.reports()
            .query(
                ids="channel==MINE",
                metrics="audienceWatchRatio",
                dimensions="elapsedVideoTimeRatio",
                filters=f"video=={post.external_id}",
                startDate=start.isoformat(),
                endDate=end.isoformat(),
            )
            .execute()
        )
        payload["retention"] = {"curve": retention.get("rows") or []}
        return payload
    except Exception as exc:
        log.warning("YouTube analytics failed: %s", exc)
        return {"warning": str(exc)}


async def _x(session: Session, post: PostRow, client: httpx.AsyncClient | None) -> dict[str, Any]:
    token = account_token(session, "x") or {}
    access = str(token.get("token") or "")
    ids: list[str] = []
    raw_ids = post.external_ids.get("ids") if isinstance(post.external_ids, dict) else None
    if isinstance(raw_ids, list):
        ids = [str(item) for item in raw_ids]
    if post.external_id:
        ids = ids or [post.external_id]
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        if access and ids:
            resp = await http.get(
                X_TWEETS_LOOKUP,
                headers={"Authorization": f"Bearer {access}"},
                params={"ids": ",".join(ids), "tweet.fields": "public_metrics"},
            )
            if resp.status_code in {403, 429} or resp.status_code >= 400:
                fallback = _browser_metrics("x", post.url or "")
                return fallback or {"warning": f"X metrics unavailable ({resp.status_code})"}
            data = resp.json().get("data") or []
            totals = {"views": 0, "likes": 0, "comments": 0, "shares": 0, "reach": 0}
            for item in data:
                metrics = item.get("public_metrics") or {}
                totals["views"] += int(metrics.get("impression_count") or 0)
                totals["likes"] += int(metrics.get("like_count") or 0)
                totals["comments"] += int(metrics.get("reply_count") or 0)
                totals["shares"] += int(metrics.get("retweet_count") or 0)
            totals["reach"] = totals["views"]
            return totals
        fallback = _browser_metrics("x", post.url or "")
        return fallback or {}
    finally:
        if own:
            await http.aclose()


def _linkedin(post: PostRow) -> dict[str, Any]:
    fallback = _browser_metrics("linkedin", post.url or "")
    if fallback:
        return fallback
    return {"warning": "LinkedIn metrics require the browser extractor"}


async def sync_due(session: Session, settings: Settings | None = None) -> int:
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    count = 0
    posts = session.scalars(
        select(PostRow).where(PostRow.status.in_(("published", "dry_run_published")))
    ).all()
    for post in posts:
        latest = session.scalars(
            select(PostMetric).where(PostMetric.post_id == post.id).order_by(PostMetric.ts.desc())
        ).first()
        age_anchor = post.scheduled_at or now
        age = now - (age_anchor if age_anchor.tzinfo else age_anchor.replace(tzinfo=UTC))
        if age > timedelta(days=90):
            continue
        interval = timedelta(hours=3) if age <= timedelta(days=14) else timedelta(days=1)
        if latest is not None and latest.ts is not None:
            last = latest.ts if latest.ts.tzinfo else latest.ts.replace(tzinfo=UTC)
            if now - last < interval:
                continue
        await sync_metrics(session, post, cfg)
        count += 1
    return count
