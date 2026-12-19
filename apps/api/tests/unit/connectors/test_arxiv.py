from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.arxiv import ArxivConnector, parse_arxiv_feed

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "arxiv"


@pytest.mark.asyncio
@respx.mock
async def test_arxiv_search_and_trending() -> None:
    xml = (FIXTURE / "search_api.xml").read_text(encoding="utf-8")
    respx.get(url__regex=r"http://export\.arxiv\.org/api/query.*").mock(
        return_value=Response(200, text=xml)
    )
    settings = Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]
    connector = ArxivConnector(settings)
    docs = await connector.search("vector search", limit=5)
    assert docs[0].title.startswith("Efficient Vector")
    assert docs[0].published_at is not None
    trending = await connector.trending(limit=5)
    assert trending[0].source_type == "arxiv"
    assert parse_arxiv_feed(xml)[0].author == "Ada Lovelace"
