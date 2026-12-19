"""Lobsters hottest and search JSON."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

HOTTEST = "https://lobste.rs/hottest.json"
SEARCH = "https://lobste.rs/search.json"


class LobstersConnector:
    source_type = "lobsters"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("lobsters", kind="search")[:limit]
        async with new_client() as client:
            payload = await get_json(client, SEARCH, params={"q": query})
        rows = payload if isinstance(payload, list) else []
        return [_story(row) for row in rows][:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("lobsters", kind="search")[0]
        ident = external_id_or_url.rstrip("/").split("/")[-1]
        async with new_client() as client:
            payload = await get_json(client, f"https://lobste.rs/s/{quote_plus(ident)}.json")
        return _story(payload)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("lobsters", kind="trending")[:limit]
        async with new_client() as client:
            payload = await get_json(client, HOTTEST)
        rows = payload if isinstance(payload, list) else []
        return [_story(row) for row in rows][:limit]


def _story(row: dict[str, Any]) -> SourceDoc:
    submitter = row.get("submitter_user")
    author = None
    if isinstance(submitter, dict):
        author = submitter.get("username")
    elif isinstance(submitter, str):
        author = submitter
    short_id = str(row.get("short_id") or "")
    return SourceDoc(
        source_type="lobsters",
        external_id=short_id,
        url=str(row.get("url") or row.get("comments_url") or f"https://lobste.rs/s/{short_id}"),
        title=str(row.get("title") or ""),
        text=clip(str(row.get("description") or "")),
        author=author,
        published_at=parse_datetime(row.get("created_at")),
        engagement={
            "score": as_int(row.get("score")),
            "comments": as_int(row.get("comment_count")),
        },
        raw=row,
    )
