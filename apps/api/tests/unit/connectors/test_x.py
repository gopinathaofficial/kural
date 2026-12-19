import pytest

from kural.config import Settings
from kural.connectors.x import XConnector


@pytest.mark.asyncio
async def test_x_search_and_trending_fake() -> None:
    settings = Settings(_env_file=None, fake_social=True)  # type: ignore[call-arg]
    connector = XConnector(settings)
    docs = await connector.search("vector databases", limit=5)
    trending = await connector.trending(pillar="ai_ml", limit=5)
    assert docs[0].engagement["likes"] == 200
    assert trending[0].source_type == "x"
