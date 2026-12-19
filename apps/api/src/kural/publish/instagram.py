"""Instagram Reels publisher using the resumable rupload flow."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from kural.config import Settings, get_settings
from kural.publish.base import PostResult
from kural.publish.captions import instagram_caption

GRAPH = "https://graph.facebook.com/v21.0"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload/v21.0"


class InstagramPublisher:
    platform = "instagram"

    def __init__(
        self,
        token: str,
        ig_user_id: str,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.token = token
        self.ig_user_id = ig_user_id
        self.settings = settings or get_settings()
        self._client = client

    async def publish(
        self,
        video_path: str,
        thumb_path: str | None,
        captions: dict[str, Any],
        schedule: datetime | None,
    ) -> PostResult:
        del thumb_path, schedule
        own_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120.0)
        try:
            media_id = await _publish_reel(
                client, self.ig_user_id, self.token, video_path, instagram_caption(captions)
            )
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))
        finally:
            if own_client:
                await client.aclose()
        return PostResult(
            platform=self.platform,
            status="published",
            external_id=media_id,
            url=f"https://www.instagram.com/reel/{media_id}",
        )


async def _publish_reel(
    client: httpx.AsyncClient,
    ig_user_id: str,
    token: str,
    video_path: str,
    caption: str,
) -> str:
    create = await client.post(
        f"{GRAPH}/{ig_user_id}/media",
        params={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "access_token": token,
        },
    )
    create.raise_for_status()
    container = create.json()
    container_id = str(container.get("id") or "")
    uri = str(container.get("uri") or f"{RUPLOAD}/{container_id}")
    if not container_id:
        raise RuntimeError(f"Instagram did not return a container id: {container}")

    data = await asyncio.to_thread(Path(video_path).read_bytes)
    upload = await client.post(
        uri,
        headers={
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(len(data)),
            "Content-Type": "application/octet-stream",
        },
        content=data,
    )
    upload.raise_for_status()

    for _ in range(30):
        status = await client.get(
            f"{GRAPH}/{container_id}",
            params={"fields": "status_code", "access_token": token},
        )
        status.raise_for_status()
        code = str(status.json().get("status_code") or "")
        if code == "FINISHED":
            break
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram container {container_id} status {code}")
        await asyncio.sleep(2)
    else:
        raise RuntimeError(f"Instagram container {container_id} did not finish")

    published = await client.post(
        f"{GRAPH}/{ig_user_id}/media_publish",
        params={"creation_id": container_id, "access_token": token},
    )
    published.raise_for_status()
    media_id = str(published.json().get("id") or "")
    if not media_id:
        raise RuntimeError(f"Instagram publish returned no id: {published.json()}")
    return media_id
