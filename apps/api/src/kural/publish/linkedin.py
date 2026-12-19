"""LinkedIn publisher: images, documents, videos, and text posts via /rest."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

import httpx

from kural.config import Settings, get_settings
from kural.publish.base import PostResult, PublishRequest

# Verified against LinkedIn Posts API and Images API (Microsoft Learn).
LI_API = "https://api.linkedin.com"
LI_POSTS = f"{LI_API}/rest/posts"
LI_IMAGES_INIT = f"{LI_API}/rest/images?action=initializeUpload"
LI_DOCUMENTS_INIT = f"{LI_API}/rest/documents?action=initializeUpload"
LI_VIDEOS_INIT = f"{LI_API}/rest/videos?action=initializeUpload"
LI_VIDEOS_FINALIZE = f"{LI_API}/rest/videos?action=finalizeUpload"
LI_USERINFO = f"{LI_API}/v2/userinfo"
LI_TOKEN = "https://www.linkedin.com/oauth/v2/accessToken"
LI_AUTHORIZE = "https://www.linkedin.com/oauth/v2/authorization"
LI_SCOPES = "openid profile w_member_social"
RESTLI_HEADER = "X-Restli-Protocol-Version"
RESTLI_VERSION = "2.0.0"
MAX_DOCUMENT_BYTES = 100 * 1024 * 1024


class LinkedInPublisher:
    platform = "linkedin"
    supported_formats: ClassVar[set[str]] = {"text", "image", "document", "video"}

    def __init__(
        self,
        token: str,
        person_urn: str,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.token = token
        self.person_urn = person_urn
        self.settings = settings or get_settings()
        self._client = client

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "LinkedIn-Version": self.settings.linkedin_api_version,
            RESTLI_HEADER: RESTLI_VERSION,
            "Content-Type": "application/json",
        }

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
                platform="linkedin",
                format="video",
                files=[],
                caption=captions or {},
                idempotency_key="legacy",
            )
        try:
            return await self._publish(req)
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))

    async def delete(self, external_id: str) -> None:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=60.0)
        try:
            encoded = external_id.replace(":", "%3A")
            resp = await client.delete(f"{LI_POSTS}/{encoded}", headers=self._headers())
            resp.raise_for_status()
        finally:
            if own:
                await client.aclose()

    async def _publish(self, req: PublishRequest) -> PostResult:
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=180.0)
        try:
            commentary = str(
                (req.caption or {}).get("text")
                or (req.caption or {}).get("commentary")
                or (req.caption or {}).get("caption")
                or ""
            )
            content: dict[str, Any] | None = None
            if req.format == "image":
                if not req.files:
                    raise RuntimeError("LinkedIn image post needs a file")
                urn = await self._upload_image(client, req.files[0].path)
                content = {"media": {"id": urn, "altText": req.files[0].alt or commentary[:120]}}
            elif req.format == "document":
                if not req.files:
                    raise RuntimeError("LinkedIn document post needs a PDF")
                path = Path(req.files[0].path)
                size = await asyncio.to_thread(lambda: path.stat().st_size)
                if size > MAX_DOCUMENT_BYTES:
                    raise RuntimeError("LinkedIn documents must be at most 100 MB")
                urn = await self._upload_document(client, str(path))
                title = str((req.caption or {}).get("title") or path.stem)
                content = {"media": {"id": urn, "title": title}}
            elif req.format == "video":
                if not req.files:
                    raise RuntimeError("LinkedIn video post needs a file")
                urn = await self._upload_video(client, req.files[0].path)
                title = str((req.caption or {}).get("title") or "Video")
                content = {"media": {"id": urn, "title": title}}
            body: dict[str, Any] = {
                "author": self.person_urn,
                "commentary": commentary,
                "visibility": "PUBLIC",
                "distribution": {"feedDistribution": "MAIN_FEED"},
                "lifecycleState": "PUBLISHED",
            }
            if content is not None:
                body["content"] = content
            resp = await client.post(LI_POSTS, headers=self._headers(), json=body)
            resp.raise_for_status()
            post_id = resp.headers.get("x-restli-id") or resp.headers.get("X-RestLi-Id") or ""
            if not post_id:
                post_id = str((resp.json() or {}).get("id") or "")
            if not post_id:
                raise RuntimeError("LinkedIn post response missing x-restli-id")
            return PostResult(
                platform=self.platform,
                status="published",
                external_id=post_id,
                url=f"https://www.linkedin.com/feed/update/{post_id}",
                raw={"id": post_id},
            )
        finally:
            if own:
                await client.aclose()

    async def _upload_image(self, client: httpx.AsyncClient, path: str) -> str:
        init = await client.post(
            LI_IMAGES_INIT,
            headers=self._headers(),
            json={"initializeUploadRequest": {"owner": self.person_urn}},
        )
        init.raise_for_status()
        value = init.json().get("value") or {}
        upload_url = str(value.get("uploadUrl") or "")
        image_urn = str(value.get("image") or "")
        if not upload_url or not image_urn:
            raise RuntimeError(f"LinkedIn image initialize failed: {init.json()}")
        data = await asyncio.to_thread(Path(path).read_bytes)
        put = await client.put(
            upload_url,
            content=data,
            headers={"Authorization": f"Bearer {self.token}"},
        )
        put.raise_for_status()
        return image_urn

    async def _upload_document(self, client: httpx.AsyncClient, path: str) -> str:
        init = await client.post(
            LI_DOCUMENTS_INIT,
            headers=self._headers(),
            json={"initializeUploadRequest": {"owner": self.person_urn}},
        )
        init.raise_for_status()
        value = init.json().get("value") or {}
        upload_url = str(value.get("uploadUrl") or "")
        document_urn = str(value.get("document") or "")
        if not upload_url or not document_urn:
            raise RuntimeError(f"LinkedIn document initialize failed: {init.json()}")
        data = await asyncio.to_thread(Path(path).read_bytes)
        put = await client.put(
            upload_url,
            content=data,
            headers={"Authorization": f"Bearer {self.token}"},
        )
        put.raise_for_status()
        return document_urn

    async def _upload_video(self, client: httpx.AsyncClient, path: str) -> str:
        data = await asyncio.to_thread(Path(path).read_bytes)
        init = await client.post(
            LI_VIDEOS_INIT,
            headers=self._headers(),
            json={
                "initializeUploadRequest": {
                    "owner": self.person_urn,
                    "fileSizeBytes": len(data),
                    "uploadCaptions": False,
                    "uploadThumbnail": False,
                }
            },
        )
        init.raise_for_status()
        value = init.json().get("value") or {}
        video_urn = str(value.get("video") or "")
        instructions = value.get("uploadInstructions") or []
        if not video_urn or not isinstance(instructions, list):
            raise RuntimeError(f"LinkedIn video initialize failed: {init.json()}")
        etags: list[str] = []
        for part in instructions:
            if not isinstance(part, dict):
                continue
            first = int(part.get("firstByte") or 0)
            last = int(part.get("lastByte") or (len(data) - 1))
            upload_url = str(part.get("uploadUrl") or "")
            chunk = data[first : last + 1]
            put = await client.put(
                upload_url,
                content=chunk,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            put.raise_for_status()
            etag = put.headers.get("ETag") or put.headers.get("etag") or ""
            etags.append(etag.strip('"'))
        finalize = await client.post(
            LI_VIDEOS_FINALIZE,
            headers=self._headers(),
            json={
                "finalizeUploadRequest": {
                    "video": video_urn,
                    "uploadToken": "",
                    "uploadedPartIds": etags,
                }
            },
        )
        finalize.raise_for_status()
        return video_urn
