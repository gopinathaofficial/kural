"""X connector. Live traffic goes through the logged-in browser extractors."""

from __future__ import annotations

from datetime import datetime

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.pillars import keywords_for


class XConnector:
    source_type = "x"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social or self.settings.fake_browser:
            return load_fixture_docs("x", kind="search")[:limit]
        from kural.browser.extractors.x import search as x_search

        return await x_search(query, mode="top", limit=limit)

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social or self.settings.fake_browser:
            return load_fixture_docs("x", kind="search")[0]
        from kural.browser.extractors.x import thread

        docs = await thread(external_id_or_url)
        if not docs:
            raise LookupError(external_id_or_url)
        return docs[0]

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        if self.settings.fake_social or self.settings.fake_browser:
            return load_fixture_docs("x", kind="trending")[:limit]
        query = " OR ".join(keywords_for(pillar)[:3]) + " (tech OR programming)"
        from kural.browser.extractors.x import search as x_search

        return await x_search(query, mode="latest", limit=limit)
