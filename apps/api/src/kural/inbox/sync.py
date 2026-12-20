"""Sync comments from Instagram, YouTube, X, and LinkedIn."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import Settings, get_settings
from kural.db.models import Comment, PostRow
from kural.publish.accounts import account_token
from kural.publish.instagram import GRAPH

log = logging.getLogger("kural.inbox")
X_MENTIONS = "https://api.x.com/2/users/{user_id}/mentions"


def _browser_comments(platform: str, target: str) -> list[dict[str, Any]]:
    module_name = f"kural.browser.extractors.{platform}"
    try:
        module = __import__(module_name, fromlist=["extract_comments"])
    except Exception:
        log.warning("browser extractor %s is not available; skipping comment fallback", module_name)
        return []
    extract = getattr(module, "extract_comments", None) or getattr(module, "comments", None)
    if extract is None:
        log.warning("browser extractor %s has no comments helper", module_name)
        return []
    try:
        result = extract(target)
        return result if isinstance(result, list) else []
    except Exception as exc:
        log.warning("browser comment extractor %s failed: %s", module_name, exc)
        return []


def upsert_comment(session: Session, payload: dict[str, Any]) -> Comment:
    external_id = str(payload.get("external_id") or payload.get("id") or "")
    row = session.scalars(select(Comment).where(Comment.external_id == external_id)).first()
    if row is None:
        row = Comment(
            id=str(ULID()), external_id=external_id, platform=str(payload.get("platform") or "")
        )
    row.platform = str(payload.get("platform") or row.platform)
    row.post_id = payload.get("post_id") or row.post_id
    row.owner_post_id = payload.get("owner_post_id") or payload.get("post_id") or row.owner_post_id
    row.account_id = payload.get("account_id") or row.account_id
    row.parent_external_id = payload.get("parent_external_id")
    row.author = str(payload.get("author") or payload.get("username") or "")
    row.text = str(payload.get("text") or "")
    ts = payload.get("ts") or payload.get("timestamp")
    if isinstance(ts, str):
        row.ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    elif isinstance(ts, datetime):
        row.ts = ts
    row.like_count = int(payload.get("like_count") or 0)
    session.add(row)
    session.flush()
    return row


async def sync_inbox(
    session: Session,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
    fixtures: list[dict[str, Any]] | None = None,
) -> int:
    if fixtures is not None:
        for item in fixtures:
            upsert_comment(session, item)
        return len(fixtures)
    cfg = settings or get_settings()
    if cfg.fake_social:
        fixtures = [
            {
                "external_id": "fake-c1",
                "platform": "instagram",
                "author": "ada",
                "text": "How does chaining work?",
            },
            {
                "external_id": "fake-c2",
                "platform": "youtube",
                "author": "lin",
                "text": "Please cover load factor next.",
            },
            {
                "external_id": "fake-c3",
                "platform": "x",
                "author": "sam",
                "text": "Clear explanation, thanks.",
            },
        ]
        for item in fixtures:
            upsert_comment(session, item)
        return len(fixtures)
    count = 0
    cutoff = datetime.now(UTC) - timedelta(days=30)
    posts = session.scalars(select(PostRow).where(PostRow.status == "published")).all()
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        for post in posts:
            if post.platform == "instagram":
                count += await _instagram_comments(session, post, http)
            elif post.platform == "youtube":
                count += _youtube_comments(session, post, cfg)
            elif post.platform == "x":
                count += await _x_mentions(session, post, http)
            elif post.platform == "linkedin":
                for item in _browser_comments("linkedin", post.url or post.external_id or ""):
                    item["platform"] = "linkedin"
                    item["post_id"] = post.id
                    upsert_comment(session, item)
                    count += 1
        del cutoff
        return count
    finally:
        if own:
            await http.aclose()


async def _instagram_comments(session: Session, post: PostRow, client: httpx.AsyncClient) -> int:
    token = account_token(session, "instagram") or {}
    access = str(token.get("token") or "")
    if not access or not post.external_id:
        return 0
    resp = await client.get(
        f"{GRAPH}/{post.external_id}/comments",
        params={
            "fields": (
                "id,text,username,timestamp,like_count,"
                "replies{id,text,username,timestamp,like_count}"
            ),
            "access_token": access,
        },
    )
    if resp.status_code >= 400:
        return 0
    count = 0
    for item in resp.json().get("data") or []:
        upsert_comment(
            session,
            {
                "platform": "instagram",
                "post_id": post.id,
                "external_id": item.get("id"),
                "author": item.get("username"),
                "text": item.get("text"),
                "timestamp": item.get("timestamp"),
                "like_count": item.get("like_count") or 0,
            },
        )
        count += 1
        replies = ((item.get("replies") or {}).get("data")) or []
        for reply in replies:
            upsert_comment(
                session,
                {
                    "platform": "instagram",
                    "post_id": post.id,
                    "external_id": reply.get("id"),
                    "parent_external_id": item.get("id"),
                    "author": reply.get("username"),
                    "text": reply.get("text"),
                    "timestamp": reply.get("timestamp"),
                    "like_count": reply.get("like_count") or 0,
                },
            )
            count += 1
    return count


def _youtube_comments(session: Session, post: PostRow, settings: Settings) -> int:
    token = account_token(session, "youtube")
    if not token or not post.external_id:
        return 0
    try:
        from googleapiclient.discovery import build

        from kural.publish.youtube import credentials_from_token

        youtube = build(
            "youtube",
            "v3",
            credentials=credentials_from_token(token, settings),
            cache_discovery=False,
        )
        response = (
            youtube.commentThreads()
            .list(part="snippet,replies", videoId=post.external_id, maxResults=50)
            .execute()
        )
    except Exception as exc:
        log.warning("YouTube comments failed: %s", exc)
        return 0
    count = 0
    for thread in response.get("items") or []:
        snippet = ((thread.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
        comment_id = ((thread.get("snippet") or {}).get("topLevelComment") or {}).get("id")
        upsert_comment(
            session,
            {
                "platform": "youtube",
                "post_id": post.id,
                "external_id": comment_id,
                "author": snippet.get("authorDisplayName"),
                "text": snippet.get("textOriginal") or snippet.get("textDisplay"),
                "timestamp": snippet.get("publishedAt"),
                "like_count": snippet.get("likeCount") or 0,
            },
        )
        count += 1
    return count


async def _x_mentions(session: Session, post: PostRow, client: httpx.AsyncClient) -> int:
    token = account_token(session, "x") or {}
    access = str(token.get("token") or "")
    user_id = str(token.get("account_id") or "")
    if access and user_id:
        resp = await client.get(
            X_MENTIONS.format(user_id=user_id),
            headers={"Authorization": f"Bearer {access}"},
            params={"tweet.fields": "author_id,created_at,public_metrics,conversation_id"},
        )
        if resp.status_code < 400:
            count = 0
            for item in resp.json().get("data") or []:
                upsert_comment(
                    session,
                    {
                        "platform": "x",
                        "post_id": post.id,
                        "external_id": item.get("id"),
                        "author": item.get("author_id"),
                        "text": item.get("text"),
                        "timestamp": item.get("created_at"),
                    },
                )
                count += 1
            return count
    handle = str(token.get("username") or "gopinath")
    items = _browser_comments("x", f"@{handle}")
    count = 0
    for item in items:
        item["platform"] = "x"
        item["post_id"] = post.id
        upsert_comment(session, item)
        count += 1
    return count
