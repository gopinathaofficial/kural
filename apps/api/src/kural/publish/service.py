"""Idempotent publish of renders and studio assets."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import Settings, get_settings
from kural.db.models import Asset, AssetVersion, PostRow, RenderRow, ScriptRow
from kural.publish.accounts import account_token
from kural.publish.base import MediaFile, PostResult, Publisher, PublishRequest
from kural.publish.dry_run import DryRunPublisher
from kural.publish.instagram import InstagramPublisher
from kural.publish.linkedin import LinkedInPublisher
from kural.publish.tokens import load_token
from kural.publish.x import XPublisher
from kural.publish.youtube import YouTubePublisher
from kural.telemetry import traced

MAX_ATTEMPTS = 3

KIND_FORMAT: dict[str, tuple[str, str]] = {
    "reel": ("instagram", "reel"),
    "carousel": ("instagram", "carousel"),
    "image_post": ("instagram", "image"),
    "thread": ("x", "thread"),
    "li_post": ("linkedin", "text"),
    "linkedin": ("linkedin", "text"),
    "li_doc": ("linkedin", "document"),
    "linkedin_doc": ("linkedin", "document"),
    "yt_long": ("youtube", "video"),
    "thumbnail": ("youtube", "video"),
    "story": ("instagram", "story"),
    "footage_edit": ("youtube", "video"),
    "blog": ("linkedin", "text"),
}


def publisher_for(session: Session, platform: str, settings: Settings | None = None) -> Any:
    cfg = settings or get_settings()
    if cfg.publish_dry_run or cfg.fake_social:
        return DryRunPublisher(platform)
    token = account_token(session, platform) or load_token(session, platform)
    if platform == "youtube":
        if not token:
            raise RuntimeError("YouTube is not connected")
        return YouTubePublisher(token, cfg)
    if platform == "instagram":
        if not token or not token.get("token"):
            raise RuntimeError("Instagram is not connected")
        ig_user = str(token.get("ig_user_id") or cfg.ig_user_id)
        if not ig_user:
            raise RuntimeError("IG_USER_ID is empty")
        return InstagramPublisher(str(token["token"]), ig_user, cfg)
    if platform == "x":
        if not token or not token.get("token"):
            raise RuntimeError("X is not connected")
        return XPublisher(str(token["token"]), cfg, session=session)
    if platform == "linkedin":
        if not token or not token.get("token"):
            raise RuntimeError("LinkedIn is not connected")
        person = str(token.get("person_urn") or "")
        if not person:
            account_id = str(token.get("account_id") or "")
            person = f"urn:li:person:{account_id}" if account_id else ""
        if not person:
            raise RuntimeError("LinkedIn person URN is missing")
        return LinkedInPublisher(str(token["token"]), person, cfg)
    raise RuntimeError(f"unknown platform {platform}")


def files_for_asset(
    session: Session, asset: Asset, settings: Settings | None = None
) -> list[MediaFile]:
    cfg = settings or get_settings()
    version = (
        session.query(AssetVersion)
        .filter(AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version)
        .one_or_none()
    )
    files: list[MediaFile] = []
    raw_files = list(version.files) if version is not None else []
    for item in raw_files:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "")
        if not path:
            continue
        resolved = path if Path(path).is_file() else str(Path(cfg.data_dir) / path)
        files.append(
            MediaFile(
                path=resolved,
                mime=str(item.get("mime") or _mime_for(resolved)),
                alt=str(item.get("alt") or ""),
                role=str(item.get("role") or ""),
            )
        )
    if files:
        return files
    return _fallback_files(asset, cfg)


def _fallback_files(asset: Asset, settings: Settings) -> list[MediaFile]:
    data = Path(settings.data_dir)
    version = asset.current_version or 1
    kind = asset.kind
    if kind == "reel":
        path = data / "jobs" / asset.id / "reel.mp4"
        return [MediaFile(path=str(path), mime="video/mp4", role="video")]
    if kind in {"carousel", "image_post", "story", "thumbnail", "li_doc", "linkedin_doc"}:
        folder = data / "posts" / asset.id / f"v{version}"
        slides = sorted(folder.glob("slide-*.png"))
        files = [MediaFile(path=str(slide), mime="image/png", role="slide") for slide in slides]
        pdf = folder / "deck.pdf"
        if pdf.is_file():
            files.append(MediaFile(path=str(pdf), mime="application/pdf", role="document"))
        return files
    if kind == "footage_edit":
        path = data / "edits" / asset.id / f"v{version}" / "output.mp4"
        return [MediaFile(path=str(path), mime="video/mp4", role="video")]
    return []


def _mime_for(path: str) -> str:
    suffix = Path(path).suffix.lower()
    return {
        ".mp4": "video/mp4",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".pdf": "application/pdf",
        ".srt": "application/octet-stream",
    }.get(suffix, "application/octet-stream")


def request_for_asset(
    session: Session,
    asset: Asset,
    platform: str,
    fmt: str,
    caption: dict[str, Any] | None = None,
    schedule_at: datetime | None = None,
    settings: Settings | None = None,
) -> PublishRequest:
    files = files_for_asset(session, asset, settings)
    version = (
        session.query(AssetVersion)
        .filter(AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version)
        .one_or_none()
    )
    doc = dict(version.doc) if version is not None else {}
    payload = dict(caption or {})
    if not payload:
        payload = {
            "caption": doc.get("caption") or doc.get("text") or asset.title,
            "text": doc.get("text") or doc.get("caption") or asset.title,
            "title": doc.get("title") or asset.title,
            "items": doc.get("items") or doc.get("tweets") or [],
        }
    return PublishRequest(
        platform=platform,
        format=fmt,
        files=files,
        caption=payload,
        schedule_at=schedule_at,
        idempotency_key=f"{asset.id}:{asset.current_version}:{platform}:{fmt}",
    )


async def publish_request(
    session: Session,
    req: PublishRequest,
    *,
    post: PostRow | None = None,
    settings: Settings | None = None,
) -> PostRow:
    cfg = settings or get_settings()
    publisher = publisher_for(session, req.platform, cfg)
    result = await _publish_with_retry(publisher, req)
    row = post or PostRow(
        id=str(ULID()),
        render_id=req.idempotency_key[:64],
        platform=req.platform,
        status="pending",
    )
    row.status = result.status
    row.external_id = result.external_id
    row.url = result.url
    row.error = result.error or result.warning
    row.caption = req.caption
    row.captions = req.caption
    row.format = req.format
    if result.external_ids:
        row.external_ids = {"ids": result.external_ids}
    if result.raw:
        stored = dict(row.caption or {})
        stored["_raw"] = result.raw
        row.caption = stored
    session.add(row)
    session.flush()
    if result.status == "published":
        from kural.analytics.features import write_features

        write_features(session, row)
    return row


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
        if scheduled_at is not None and scheduled_at > datetime.now(UTC) and not (
            cfg.publish_dry_run or cfg.fake_social
        ):
            raise RuntimeError("Live scheduling requires a reviewed delivery.")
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


def _caption_dict(value: object) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def delivery_key(row: PostRow) -> str:
    snapshot = dict(row.snapshot or {})
    return f"{row.id}:{snapshot.get('asset_version_id')}"


def _files_from_snapshot(snapshot: dict[str, Any]) -> list[MediaFile]:
    files: list[MediaFile] = []
    for item in snapshot.get("files") or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "")
        if not path:
            continue
        files.append(
            MediaFile(
                path=path,
                mime=str(item.get("mime") or "application/octet-stream"),
                alt=str(item.get("alt") or ""),
                role=str(item.get("role") or item.get("kind") or ""),
            )
        )
    return files


def _apply_result(row: PostRow, result: PostResult) -> None:
    row.status = "dry_run_published"
    row.external_id = result.external_id
    row.url = result.url
    row.error = result.error or result.warning
    row.mode = "dry_run"
    row.outcome = "accepted"
    if result.external_ids:
        row.external_ids = {"ids": result.external_ids}


async def _lookup_outcome(session: Session, row: PostRow, settings: Settings) -> PostResult | None:
    publisher = publisher_for(session, row.platform, settings)
    lookup = getattr(publisher, "lookup", None)
    if lookup is None:
        return None
    found = lookup(delivery_key(row))
    if hasattr(found, "__await__"):
        found = await found
    return found if isinstance(found, PostResult) else None


async def reconcile_delivery(
    session: Session, row: PostRow, settings: Settings | None = None
) -> str:
    """Resolve an unknown provider outcome before any retry."""
    cfg = settings or get_settings()
    found = await _lookup_outcome(session, row, cfg)
    if found is not None:
        _apply_result(row, found)
        session.add(row)
        return "accepted"
    publisher = publisher_for(session, row.platform, cfg)
    lookup_supported = getattr(publisher, "lookup", None) is not None
    if not lookup_supported:
        row.status = "needs_reconciliation"
        row.outcome = "unknown"
        session.add(row)
        return "unresolved"
    row.status = "dry_run_scheduled"
    row.outcome = None
    row.claimed_at = None
    row.error = None
    session.add(row)
    return "retryable"


def _claim_due(session: Session, post_id: str, now: datetime) -> PostRow | None:
    from sqlalchemy import or_, update

    claimed = session.execute(
        update(PostRow)
        .where(
            PostRow.id == post_id,
            PostRow.status == "dry_run_scheduled",
            PostRow.mode == "dry_run",
            or_(PostRow.outcome.is_(None), PostRow.outcome == ""),
        )
        .values(status="publishing", claimed_at=now, attempts=PostRow.attempts + 1)
        .returning(PostRow)
    ).scalar_one_or_none()
    return claimed


async def publish_due(session: Session, settings: Settings | None = None) -> int:
    """Dispatch frozen dry-run snapshots only. Live conversion is never inferred."""
    cfg = settings or get_settings()
    if not (cfg.publish_dry_run or cfg.fake_social):
        return 0
    from sqlalchemy import or_, select

    now = datetime.now(UTC)
    pending = list(
        session.scalars(
            select(PostRow).where(
                PostRow.mode == "dry_run",
                PostRow.snapshot.is_not(None),
                or_(
                    PostRow.status == "needs_reconciliation",
                    PostRow.outcome == "unknown",
                ),
            )
        )
    )
    for row in pending:
        await reconcile_delivery(session, row, cfg)
    due_ids = list(
        session.scalars(
            select(PostRow.id).where(
                PostRow.status == "dry_run_scheduled",
                PostRow.mode == "dry_run",
                PostRow.scheduled_at.is_not(None),
                PostRow.scheduled_at <= now,
                PostRow.snapshot.is_not(None),
            )
        )
    )
    published = 0
    for post_id in due_ids:
        row = _claim_due(session, post_id, now)
        if row is None:
            continue
        session.flush()
        snapshot = dict(row.snapshot or {})
        req = PublishRequest(
            platform=row.platform,
            format=str(row.format or snapshot.get("format") or ""),
            files=_files_from_snapshot(snapshot),
            caption=_caption_dict(snapshot.get("caption") or row.caption),
            schedule_at=row.scheduled_at,
            idempotency_key=delivery_key(row),
        )
        try:
            result_row = await publish_request(session, req, post=row, settings=cfg)
            result_row.status = "dry_run_published"
            result_row.mode = "dry_run"
            result_row.outcome = "accepted"
            published += 1
        except Exception as exc:
            row.outcome = "unknown"
            row.status = "needs_reconciliation"
            row.error = str(exc)
            session.add(row)
    session.flush()
    return published


def _existing(session: Session, render_id: str, platform: str) -> PostRow | None:
    from sqlalchemy import select

    stmt = select(PostRow).where(PostRow.render_id == render_id, PostRow.platform == platform)
    return session.scalars(stmt).first()


def _new_post(render_id: str, platform: str) -> PostRow:
    return PostRow(
        id=uuid.uuid4().hex[:12], render_id=render_id, platform=platform, status="pending"
    )


async def _with_retry(
    publisher: Any,
    video: str,
    thumb: str | None,
    captions: dict[str, Any],
    schedule: datetime | None,
) -> PostResult:
    last: PostResult | None = None
    for attempt in range(MAX_ATTEMPTS):
        result = await publisher.publish(video, thumb, captions, schedule)
        if not isinstance(result, PostResult):
            raise RuntimeError("publisher returned an unexpected result")
        last = result
        if last.status != "failed":
            return last
        await asyncio.sleep(0.4 * (2**attempt))
    assert last is not None
    return last


@traced("publish", "send to platform", lambda sent: str(sent))
async def _publish_with_retry(publisher: Any, req: PublishRequest) -> PostResult:
    last: PostResult | None = None
    for attempt in range(MAX_ATTEMPTS):
        result = await publisher.publish(req)
        if not isinstance(result, PostResult):
            raise RuntimeError("publisher returned an unexpected result")
        last = result
        if last.status != "failed":
            return last
        await asyncio.sleep(0.05 * (2**attempt))
    assert last is not None
    return last


# Keep Publisher imported for type checkers / protocol users.
_ = Publisher
