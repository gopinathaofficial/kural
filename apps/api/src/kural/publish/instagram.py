"""Instagram publisher: reels (resumable), images, carousels, and stories."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

import httpx

from kural.config import Settings, get_settings
from kural.public_media_sign import sign_media_path
from kural.publish.base import PostResult, PublishRequest
from kural.publish.captions import instagram_caption
from kural.publish.tunnel import ensure_tunnel

# Existing Graph host kept; image/carousel/story shapes verified against IG User Media docs.
GRAPH = "https://graph.facebook.com/v21.0"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload/v21.0"
IG_REFRESH = "https://graph.instagram.com/refresh_access_token"
CAROUSEL_MIN = 2
CAROUSEL_MAX = 10


class InstagramPublisher:
    platform = "instagram"
    supported_formats: ClassVar[set[str]] = {"reel", "image", "carousel", "story"}

    def __init__(
        self,
        token: str,
        ig_user_id: str,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
        poll_interval: float = 2.0,
        require_tunnel: bool = True,
    ) -> None:
        self.token = token
        self.ig_user_id = ig_user_id
        self.settings = settings or get_settings()
        self._client = client
        self.poll_interval = poll_interval
        self.require_tunnel = require_tunnel

    async def publish(
        self,
        req: PublishRequest | str,
        thumb_path: str | None = None,
        captions: dict[str, Any] | None = None,
        schedule: datetime | None = None,
    ) -> PostResult:
        del thumb_path, schedule
        if isinstance(req, str):
            return await self._publish_legacy_reel(req, captions or {})
        try:
            media_id = await self._publish_request(req)
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))
        kind = "reel" if req.format == "reel" else "p"
        return PostResult(
            platform=self.platform,
            status="published",
            external_id=media_id,
            url=f"https://www.instagram.com/{kind}/{media_id}",
        )

    async def delete(self, external_id: str) -> None:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=60.0)
        try:
            resp = await client.delete(
                f"{GRAPH}/{external_id}", params={"access_token": self.token}
            )
            resp.raise_for_status()
        finally:
            if own:
                await client.aclose()

    async def _publish_legacy_reel(self, video_path: str, captions: dict[str, Any]) -> PostResult:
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

    async def _publish_request(self, req: PublishRequest) -> str:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120.0)
        try:
            caption = instagram_caption(req.caption) if req.caption else ""
            if req.format == "reel":
                video = next((item.path for item in req.files if item.mime.startswith("video")), "")
                if not video and req.files:
                    video = req.files[0].path
                return await _publish_reel(client, self.ig_user_id, self.token, video, caption)
            if req.format in {"image", "carousel", "story"} and self.require_tunnel:
                ensure_tunnel(self.settings)
            if req.format == "image":
                return await self._publish_image(client, req, caption)
            if req.format == "carousel":
                return await self._publish_carousel(client, req, caption)
            if req.format == "story":
                return await self._publish_story(client, req)
            raise RuntimeError(f"unsupported Instagram format {req.format}")
        finally:
            if own:
                await client.aclose()

    def _signed(self, path: str) -> str:
        rel = path
        data_dir = str(Path(self.settings.data_dir))
        if path.startswith(data_dir):
            rel = str(Path(path).resolve().relative_to(Path(data_dir).resolve()))
        return sign_media_path(rel.lstrip("/"))

    async def _publish_image(
        self, client: httpx.AsyncClient, req: PublishRequest, caption: str
    ) -> str:
        if not req.files:
            raise RuntimeError("Instagram image post needs a file")
        item = req.files[0]
        params: dict[str, Any] = {
            "image_url": self._signed(item.path),
            "caption": caption,
            "access_token": self.token,
        }
        if item.alt:
            params["alt_text"] = item.alt
        container_id = await _create_container(client, self.ig_user_id, params)
        await _poll_container(client, container_id, self.token, self.poll_interval)
        return await _publish_container(client, self.ig_user_id, container_id, self.token)

    async def _publish_carousel(
        self, client: httpx.AsyncClient, req: PublishRequest, caption: str
    ) -> str:
        if not (CAROUSEL_MIN <= len(req.files) <= CAROUSEL_MAX):
            raise RuntimeError(
                f"Instagram carousels accept {CAROUSEL_MIN}-{CAROUSEL_MAX} items, "
                f"got {len(req.files)}"
            )
        children: list[str] = []
        for item in req.files:
            params: dict[str, Any] = {
                "is_carousel_item": "true",
                "access_token": self.token,
            }
            if item.mime.startswith("video"):
                params["media_type"] = "VIDEO"
                params["video_url"] = self._signed(item.path)
            else:
                params["image_url"] = self._signed(item.path)
                if item.alt:
                    params["alt_text"] = item.alt
            child_id = await _create_container(client, self.ig_user_id, params)
            await _poll_container(client, child_id, self.token, self.poll_interval)
            children.append(child_id)
        parent = await _create_container(
            client,
            self.ig_user_id,
            {
                "media_type": "CAROUSEL",
                "children": ",".join(children),
                "caption": caption,
                "access_token": self.token,
            },
        )
        await _poll_container(client, parent, self.token, self.poll_interval)
        return await _publish_container(client, self.ig_user_id, parent, self.token)

    async def _publish_story(self, client: httpx.AsyncClient, req: PublishRequest) -> str:
        if not req.files:
            raise RuntimeError("Instagram story needs a file")
        item = req.files[0]
        params: dict[str, Any] = {"media_type": "STORIES", "access_token": self.token}
        if item.mime.startswith("video"):
            params["video_url"] = self._signed(item.path)
        else:
            params["image_url"] = self._signed(item.path)
        container_id = await _create_container(client, self.ig_user_id, params)
        await _poll_container(client, container_id, self.token, self.poll_interval)
        return await _publish_container(client, self.ig_user_id, container_id, self.token)


async def _create_container(
    client: httpx.AsyncClient, ig_user_id: str, params: dict[str, Any]
) -> str:
    create = await client.post(f"{GRAPH}/{ig_user_id}/media", params=params)
    create.raise_for_status()
    container_id = str(create.json().get("id") or "")
    if not container_id:
        raise RuntimeError(f"Instagram did not return a container id: {create.json()}")
    return container_id


async def _poll_container(
    client: httpx.AsyncClient, container_id: str, token: str, interval: float
) -> None:
    for _ in range(30):
        status = await client.get(
            f"{GRAPH}/{container_id}",
            params={"fields": "status_code", "access_token": token},
        )
        status.raise_for_status()
        code = str(status.json().get("status_code") or "")
        if code == "FINISHED":
            return
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram container {container_id} status {code}")
        if interval:
            await asyncio.sleep(interval)
    raise RuntimeError(f"Instagram container {container_id} did not finish")


async def _publish_container(
    client: httpx.AsyncClient, ig_user_id: str, container_id: str, token: str
) -> str:
    published = await client.post(
        f"{GRAPH}/{ig_user_id}/media_publish",
        params={"creation_id": container_id, "access_token": token},
    )
    published.raise_for_status()
    media_id = str(published.json().get("id") or "")
    if not media_id:
        raise RuntimeError(f"Instagram publish returned no id: {published.json()}")
    return media_id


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
    await _poll_container(client, container_id, token, 2.0)
    return await _publish_container(client, ig_user_id, container_id, token)
