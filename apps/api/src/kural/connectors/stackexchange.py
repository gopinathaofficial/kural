"""Stack Overflow search via the Stack Exchange API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

SEARCH = "https://api.stackexchange.com/2.3/search/advanced"


class StackExchangeConnector:
    source_type = "stackoverflow"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("stackoverflow", kind="search")[:limit]
        params: dict[str, Any] = {
            "site": "stackoverflow",
            "q": query,
            "sort": "votes",
            "pagesize": limit,
            "filter": "withbody",
        }
        key = self.settings.stackexchange_key.get_secret_value().strip()
        if key:
            params["key"] = key
        async with new_client() as client:
            payload = await get_json(client, SEARCH, params=params)
        return [_question(row) for row in payload.get("items") or []][:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("stackoverflow", kind="search")[0]
        docs = await self.search(external_id_or_url, limit=1)
        if not docs:
            raise LookupError(external_id_or_url)
        return docs[0]

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar, limit
        raise NotImplementedError("stackoverflow has no trending feed")


def _question(row: dict[str, Any]) -> SourceDoc:
    owner = row.get("owner") or {}
    return SourceDoc(
        source_type="stackoverflow",
        external_id=str(row.get("question_id") or ""),
        url=str(row.get("link") or ""),
        title=str(row.get("title") or ""),
        text=clip(str(row.get("body") or row.get("title") or "")),
        author=owner.get("display_name") if isinstance(owner, dict) else None,
        published_at=parse_datetime(row.get("creation_date")),
        engagement={
            "score": as_int(row.get("score")),
            "answers": as_int(row.get("answer_count")),
            "views": as_int(row.get("view_count")),
        },
        raw=row,
    )
