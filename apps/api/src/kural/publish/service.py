"""Idempotent publish of one render to one or more platforms."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from kural.config import Settings, get_settings
from kural.db.models import PostRow, RenderRow, ScriptRow
from kural.publish.base import PostResult, Publisher
from kural.publish.dry_run import DryRunPublisher
from kural.publish.instagram import InstagramPublisher
from kural.publish.tokens import load_token
from kural.publish.youtube import YouTubePublisher

MAX_ATTEMPTS = 3


def publisher_for(session: Session, platform: str, settings: Settings | None = None) -> Publisher:
    cfg = settings or get_settings()
    if cfg.publish_dry_run:
        return DryRunPublisher(platform)
    if platform == "youtube":
        token = load_token(session, "youtube")
        if not token:
            raise RuntimeError("YouTube is not connected")
        return YouTubePublisher(token, cfg)
    if platform == "instagram":
        token = load_token(session, "instagram")
        if not token or not token.get("token"):
            raise RuntimeError("Instagram is not connected")
        ig_user = str(token.get("ig_user_id") or cfg.ig_user_id)
        if not ig_user:
            raise RuntimeError("IG_USER_ID is empty")
        return InstagramPublisher(str(token["token"]), ig_user, cfg)
    raise RuntimeError(f"unknown platform {platform}")


async def publish_render(
    session: Session,
    render: RenderRow,
    platforms: list[str],
    *,
    captions: dict[str, Any] | None = None,
    scheduled_at: datetime | None = None,
    settings: Settings | None = None,
) -> list[PostRow]:
    cfg = settings or get_settings()
    script = session.get(ScriptRow, render.script_id)
    if script is None or not script.approved:
        raise RuntimeError("script is not approved")
    qa = render.qa or {}
    if not qa.get("passed"):
        raise RuntimeError("QA has not passed")
    if not render.mp4_path:
        raise RuntimeError("render has no mp4")

    stored_captions = captions or (script.captions or {})
    results: list[PostRow] = []
    for platform in platforms:
        existing = _existing(session, render.id, platform)
        if existing and existing.status in {
            "published",
            "dry_run_published",
            "scheduled",
            "dry_run_scheduled",
        }:
            results.append(existing)
            continue
        if (
            scheduled_at is not None
            and scheduled_at > datetime.now(UTC)
            and platform == "instagram"
        ):
            row = existing or _new_post(render.id, platform)
            row.status = "scheduled"
            row.scheduled_at = scheduled_at
            row.captions = stored_captions
            session.add(row)
            results.append(row)
            continue
        publisher = publisher_for(session, platform, cfg)
        video = str(Path(cfg.data_dir) / render.mp4_path)
        thumb = str(Path(cfg.data_dir) / render.thumb_path) if render.thumb_path else None
        result = await _with_retry(publisher, video, thumb, stored_captions, scheduled_at)
        row = existing or _new_post(render.id, platform)
        row.status = result.status
        row.external_id = result.external_id
        row.url = result.url
        row.error = result.error
        row.scheduled_at = scheduled_at
        row.captions = stored_captions
        session.add(row)
        results.append(row)
    session.flush()
    return results


async def publish_due(session: Session, settings: Settings | None = None) -> int:
    cfg = settings or get_settings()
    from sqlalchemy import select

    now = datetime.now(UTC)
    stmt = select(PostRow).where(PostRow.status == "scheduled")
    count = 0
    for post in session.scalars(stmt):
        if post.scheduled_at is None or post.scheduled_at > now:
            continue
        render = session.get(RenderRow, post.render_id)
        if render is None:
            continue
        await publish_render(
            session,
            render,
            [post.platform],
            captions=post.captions,
            scheduled_at=None,
            settings=cfg,
        )
        count += 1
    return count


def _existing(session: Session, render_id: str, platform: str) -> PostRow | None:
    from sqlalchemy import select

    stmt = select(PostRow).where(PostRow.render_id == render_id, PostRow.platform == platform)
    return session.scalars(stmt).first()


def _new_post(render_id: str, platform: str) -> PostRow:
    return PostRow(
        id=uuid.uuid4().hex[:12], render_id=render_id, platform=platform, status="pending"
    )


async def _with_retry(
    publisher: Publisher,
    video: str,
    thumb: str | None,
    captions: dict[str, Any],
    schedule: datetime | None,
) -> PostResult:
    last: PostResult | None = None
    for attempt in range(MAX_ATTEMPTS):
        last = await publisher.publish(video, thumb, captions, schedule)
        if last.status != "failed":
            return last
        await asyncio.sleep(0.4 * (2**attempt))
    assert last is not None
    return last
