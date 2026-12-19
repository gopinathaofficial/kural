"""YouTube Data API search plus optional transcripts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

SEARCH = "https://www.googleapis.com/youtube/v3/search"
VIDEOS = "https://www.googleapis.com/youtube/v3/videos"


class YoutubeConnector:
    source_type = "youtube"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _key(self) -> str:
        return self.settings.yt_api_key.get_secret_value().strip()

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        if self.settings.fake_social:
            return load_fixture_docs("youtube", kind="search")[:limit]
        key = self._key()
        if not key:
            return []
        params: dict[str, Any] = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": limit,
            "key": key,
        }
        if since is not None:
            params["publishedAfter"] = since.isoformat().replace("+00:00", "Z")
        async with new_client() as client:
            payload = await get_json(client, SEARCH, params=params)
            ids = [
                str((item.get("id") or {}).get("videoId") or "")
                for item in payload.get("items") or []
            ]
            ids = [item for item in ids if item]
            stats = await _stats(client, key, ids)
        docs: list[SourceDoc] = []
        for item in payload.get("items") or []:
            docs.append(_video(item, stats.get(str((item.get("id") or {}).get("videoId") or ""))))
        return docs[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            docs = load_fixture_docs("youtube", kind="search")
            doc = docs[0]
            return doc.model_copy(update={"text": doc.text or "fixture transcript"})
        video_id = _video_id(external_id_or_url)
        key = self._key()
        snippet: dict[str, Any] = {}
        stats: dict[str, Any] = {}
        if key:
            async with new_client() as client:
                payload = await get_json(
                    client,
                    VIDEOS,
                    params={"part": "snippet,statistics", "id": video_id, "key": key},
                )
            items = payload.get("items") or []
            if items:
                snippet = items[0]
                stats = items[0].get("statistics") or {}
        transcript = _transcript(video_id)
        title = str((snippet.get("snippet") or {}).get("title") or video_id)
        return SourceDoc(
            source_type="youtube",
            external_id=video_id,
            url=f"https://www.youtube.com/watch?v={video_id}",
            title=title,
            text=clip(transcript or str((snippet.get("snippet") or {}).get("description") or "")),
            author=(snippet.get("snippet") or {}).get("channelTitle"),
            published_at=parse_datetime((snippet.get("snippet") or {}).get("publishedAt")),
            engagement={
                "views": as_int(stats.get("viewCount")),
                "likes": as_int(stats.get("likeCount")),
                "comments": as_int(stats.get("commentCount")),
            },
            raw=snippet,
        )

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("youtube", kind="trending")[:limit]
        key = self._key()
        if not key:
            return []
        async with new_client() as client:
            payload = await get_json(
                client,
                VIDEOS,
                params={
                    "part": "snippet,statistics",
                    "chart": "mostPopular",
                    "videoCategoryId": "28",
                    "maxResults": limit,
                    "key": key,
                },
            )
        return [_video(item, item.get("statistics") or {}) for item in payload.get("items") or []][
            :limit
        ]


async def _stats(client: Any, key: str, ids: list[str]) -> dict[str, dict[str, Any]]:
    if not ids:
        return {}
    payload = await get_json(
        client, VIDEOS, params={"part": "statistics", "id": ",".join(ids), "key": key}
    )
    out: dict[str, dict[str, Any]] = {}
    for item in payload.get("items") or []:
        out[str(item.get("id") or "")] = item.get("statistics") or {}
    return out


def _video(item: dict[str, Any], stats: dict[str, Any] | None) -> SourceDoc:
    ident = item.get("id")
    video_id = ident.get("videoId") if isinstance(ident, dict) else str(ident or "")
    snippet = item.get("snippet") or {}
    statistics = stats or item.get("statistics") or {}
    return SourceDoc(
        source_type="youtube",
        external_id=str(video_id),
        url=f"https://www.youtube.com/watch?v={video_id}",
        title=str(snippet.get("title") or ""),
        text=clip(str(snippet.get("description") or "")),
        author=snippet.get("channelTitle"),
        published_at=parse_datetime(snippet.get("publishedAt")),
        engagement={
            "views": as_int(statistics.get("viewCount")),
            "likes": as_int(statistics.get("likeCount")),
            "comments": as_int(statistics.get("commentCount")),
        },
        raw=item,
    )


def _video_id(value: str) -> str:
    if "v=" in value:
        return value.split("v=", 1)[1].split("&", 1)[0]
    if "youtu.be/" in value:
        return value.rsplit("/", 1)[-1]
    return value.strip()


def _transcript(video_id: str) -> str:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        fetched = YouTubeTranscriptApi().fetch(video_id)
        snippets = getattr(fetched, "snippets", fetched)
        parts: list[str] = []
        for row in snippets:
            if isinstance(row, dict):
                parts.append(str(row.get("text") or ""))
            else:
                parts.append(str(getattr(row, "text", "") or ""))
        return " ".join(parts)
    except Exception:
        return ""
