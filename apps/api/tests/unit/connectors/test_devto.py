from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.devto import DevtoConnector

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "devto"


@pytest.mark.asyncio
@respx.mock
async def test_devto_search_and_trending() -> None:
    respx.get("https://dev.to/search/feed_content").mock(
        return_value=Response(200, text=(FIXTURE / "search_api.json").read_text(encoding="utf-8"))
    )
    respx.get("https://dev.to/api/articles").mock(
        return_value=Response(200, text=(FIXTURE / "trending_api.json").read_text(encoding="utf-8"))
    )
    settings = Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]
    connector = DevtoConnector(settings)
    docs = await connector.search("vector", limit=5)
    assert docs[0].engagement["reactions"] == 88
    trending = await connector.trending(pillar="frontend", limit=5)
    assert trending[0].engagement["reactions"] == 200
