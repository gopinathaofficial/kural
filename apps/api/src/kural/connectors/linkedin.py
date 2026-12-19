"""LinkedIn connector. Live traffic goes through the logged-in browser extractors."""

from __future__ import annotations

from datetime import datetime

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs


class LinkedInConnector:
    source_type = "linkedin"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social or self.settings.fake_browser:
            return load_fixture_docs("linkedin", kind="search")[:limit]
        from kural.browser.extractors.linkedin import search as li_search

        return await li_search(query, limit=limit)

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        docs = await self.search(external_id_or_url, limit=5)
        for doc in docs:
            if external_id_or_url in {doc.url, doc.external_id}:
                return doc
        if docs:
            return docs[0]
        raise LookupError(external_id_or_url)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar, limit
        raise NotImplementedError("linkedin has no trending feed")
