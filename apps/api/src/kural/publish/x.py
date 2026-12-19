"""X (Twitter) publisher: OAuth PKCE, chunked media upload, threads, quota."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.config import Settings, get_settings
from kural.publish.base import PostResult, PublishRequest

# Verified against https://docs.x.com/x-api/media/quickstart/media-upload-chunked
X_API = "https://api.x.com"
X_AUTHORIZE = "https://x.com/i/oauth2/authorize"
X_TOKEN = f"{X_API}/2/oauth2/token"
X_USERS_ME = f"{X_API}/2/users/me"
X_TWEETS = f"{X_API}/2/tweets"
X_MEDIA_INIT = f"{X_API}/2/media/upload/initialize"
X_MEDIA_APPEND = f"{X_API}/2/media/upload/{{media_id}}/append"
X_MEDIA_FINALIZE = f"{X_API}/2/media/upload/{{media_id}}/finalize"
X_MEDIA_STATUS = f"{X_API}/2/media/upload"
X_MEDIA_METADATA = f"{X_API}/2/media/metadata"
X_SCOPES = "tweet.read tweet.write users.read media.write offline.access"
X_CHUNK_BYTES = 4 * 1024 * 1024
X_MONTHLY_POST_LIMIT = 500
PKCE_METHOD = "S256"


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:128]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def authorize_url(
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    challenge: str,
) -> str:
    query = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": X_SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": PKCE_METHOD,
        }
    )
    return f"{X_AUTHORIZE}?{query}"


def month_post_count(session: Session, now: datetime | None = None) -> int:
    from kural.db.models import PostRow

    stamp = now or datetime.now(UTC)
    rows = session.scalars(select(PostRow).where(PostRow.platform == "x")).all()
    count = 0
    for row in rows:
        if row.status not in {"published", "dry_run_published", "publishing"}:
            continue
        created = getattr(row, "scheduled_at", None)
        marker = created or stamp
        if (marker.year == stamp.year and marker.month == stamp.month) or created is None:
            count += 1
    return count


def enforce_quota(session: Session | None, limit: int = X_MONTHLY_POST_LIMIT) -> None:
    if session is None:
        return
    used = month_post_count(session)
    if used >= limit:
        raise RuntimeError(
            f"X monthly post quota reached ({used}/{limit}). Wait until next month or raise "
            "X_MONTHLY_POST_LIMIT."
        )


class XPublisher:
    platform = "x"
    supported_formats: ClassVar[set[str]] = {"text", "thread", "image", "video"}

    def __init__(
        self,
        token: str,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
        session: Session | None = None,
        monthly_limit: int = X_MONTHLY_POST_LIMIT,
        posted_ids: dict[int, str] | None = None,
    ) -> None:
        self.token = token
        self.settings = settings or get_settings()
        self._client = client
        self.session = session
        self.monthly_limit = monthly_limit
        self.posted_ids = dict(posted_ids or {})

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    async def publish(
        self,
        req: PublishRequest | str,
        thumb_path: str | None = None,
        captions: dict[str, Any] | None = None,
        schedule: datetime | None = None,
    ) -> PostResult:
        del thumb_path, schedule
        if isinstance(req, str):
            req = PublishRequest(
                platform="x",
                format="video",
                files=[],
                caption=captions or {},
                idempotency_key="legacy",
            )
        try:
            enforce_quota(self.session, self.monthly_limit)
            return await self._publish(req)
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))

    async def delete(self, external_id: str) -> None:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=60.0)
        try:
            resp = await client.delete(f"{X_TWEETS}/{external_id}", headers=self._headers())
            resp.raise_for_status()
        finally:
            if own:
                await client.aclose()

    async def _publish(self, req: PublishRequest) -> PostResult:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120.0)
        try:
            media_ids: list[str] = []
            for item in req.files:
                media_ids.append(await self._upload_media(client, item.path, item.mime, item.alt))
            texts = _thread_texts(req)
            ids: list[str] = []
            reply_to: str | None = None
            start_index = 0
            for index, existing in sorted(self.posted_ids.items()):
                if index == start_index:
                    ids.append(existing)
                    reply_to = existing
                    start_index += 1
            for index, text in enumerate(texts):
                if index < start_index:
                    continue
                payload: dict[str, Any] = {"text": text}
                if media_ids and index == 0:
                    payload["media"] = {"media_ids": media_ids}
                if reply_to:
                    payload["reply"] = {"in_reply_to_tweet_id": reply_to}
                try:
                    tweet_id = await self._create_tweet(client, payload)
                except Exception as exc:
                    return PostResult(
                        platform=self.platform,
                        status="failed",
                        error=f"thread item {index} failed: {exc}",
                        external_id=ids[0] if ids else None,
                        external_ids=ids,
                        raw={"posted": dict(self.posted_ids), "failed_index": index},
                    )
                self.posted_ids[index] = tweet_id
                ids.append(tweet_id)
                reply_to = tweet_id
            first = ids[0] if ids else None
            return PostResult(
                platform=self.platform,
                status="published",
                external_id=first,
                url=f"https://x.com/i/status/{first}" if first else None,
                external_ids=ids,
                raw={"ids": ids},
            )
        finally:
            if own:
                await client.aclose()

    async def _create_tweet(self, client: httpx.AsyncClient, payload: dict[str, Any]) -> str:
        resp = await client.post(X_TWEETS, headers=self._headers(), json=payload)
        resp.raise_for_status()
        data = resp.json().get("data") or {}
        tweet_id = str(data.get("id") or "")
        if not tweet_id:
            raise RuntimeError(f"X create tweet returned no id: {resp.json()}")
        return tweet_id

    async def _upload_media(self, client: httpx.AsyncClient, path: str, mime: str, alt: str) -> str:
        data = await asyncio.to_thread(Path(path).read_bytes)
        category = "tweet_video" if mime.startswith("video/") else "tweet_image"
        init = await client.post(
            X_MEDIA_INIT,
            headers={**self._headers(), "Content-Type": "application/json"},
            json={"media_type": mime, "total_bytes": len(data), "media_category": category},
        )
        init.raise_for_status()
        media_id = str((init.json().get("data") or {}).get("id") or "")
        if not media_id:
            raise RuntimeError(f"X media initialize returned no id: {init.json()}")
        for index, offset in enumerate(range(0, len(data), X_CHUNK_BYTES)):
            chunk = data[offset : offset + X_CHUNK_BYTES]
            append = await client.post(
                X_MEDIA_APPEND.format(media_id=media_id),
                headers=self._headers(),
                data={"segment_index": str(index)},
                files={"media": ("chunk", chunk, mime)},
            )
            append.raise_for_status()
        finalize = await client.post(
            X_MEDIA_FINALIZE.format(media_id=media_id), headers=self._headers()
        )
        finalize.raise_for_status()
        processing = (finalize.json().get("data") or {}).get("processing_info")
        if processing or mime.startswith("video/"):
            await self._wait_media(client, media_id)
        if alt:
            meta = await client.post(
                X_MEDIA_METADATA,
                headers=self._headers(),
                json={"id": media_id, "metadata": {"alt_text": {"text": alt[:1000]}}},
            )
            meta.raise_for_status()
        return media_id

    async def _wait_media(self, client: httpx.AsyncClient, media_id: str) -> None:
        import asyncio

        for _ in range(30):
            status = await client.get(
                X_MEDIA_STATUS,
                headers=self._headers(),
                params={"command": "STATUS", "media_id": media_id},
            )
            status.raise_for_status()
            info = (status.json().get("data") or {}).get("processing_info") or {}
            state = str(info.get("state") or "succeeded")
            if state == "succeeded":
                return
            if state == "failed":
                raise RuntimeError(f"X media {media_id} processing failed")
            await asyncio.sleep(float(info.get("check_after_secs") or 1))
        raise RuntimeError(f"X media {media_id} did not finish processing")


def _thread_texts(req: PublishRequest) -> list[str]:
    caption = req.caption or {}
    items = caption.get("items") or caption.get("thread") or caption.get("tweets")
    if isinstance(items, list) and items:
        texts = []
        for item in items:
            if isinstance(item, dict):
                texts.append(str(item.get("text") or item.get("caption") or ""))
            else:
                texts.append(str(item))
        return [text for text in texts if text]
    text = str(caption.get("text") or caption.get("caption") or caption.get("body") or "")
    return [text or " "]
