from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.lobsters import LobstersConnector

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "lobsters"


@pytest.mark.asyncio
@respx.mock
async def test_lobsters_search_and_trending() -> None:
    respx.get("https://lobste.rs/search.json").mock(
        return_value=Response(200, text=(FIXTURE / "search_api.json").read_text(encoding="utf-8"))
    )
    respx.get("https://lobste.rs/hottest.json").mock(
        return_value=Response(200, text=(FIXTURE / "hottest_api.json").read_text(encoding="utf-8"))
    )
    settings = Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]
    connector = LobstersConnector(settings)
    docs = await connector.search("postgres", limit=5)
    assert docs[0].engagement["score"] == 45
    trending = await connector.trending(limit=5)
    assert trending[0].engagement["comments"] == 30
