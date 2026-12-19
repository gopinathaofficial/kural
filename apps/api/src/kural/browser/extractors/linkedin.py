"""LinkedIn extractors. Full Playwright path lands in S2b."""

from __future__ import annotations

from kural.connectors.base import SourceDoc

SELECTORS: dict[str, str] = {"post": "div.feed-shared-update-v2"}


async def search(query: str, limit: int = 20) -> list[SourceDoc]:
    del query, limit
    return []


def parse_search_html(html: str, *, limit: int = 20) -> list[SourceDoc]:
    del html, limit
    return []
