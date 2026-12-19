from pathlib import Path

import pytest

from kural.config import Settings
from kural.connectors.reddit import RedditConnector, post_from_mapping
from kural.connectors.scoring import engagement_score

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "reddit"


def test_reddit_listing_parse() -> None:
    import json

    payload = json.loads((FIXTURE / "listing.json").read_text(encoding="utf-8"))
    doc = post_from_mapping(payload["data"]["children"][0])
    assert doc.engagement["score"] == 412
    assert doc.engagement["comments"] == 88
    assert doc.published_at is not None
    assert 0 <= engagement_score(doc) <= 1


@pytest.mark.asyncio
async def test_reddit_search_and_trending_fake_social() -> None:
    settings = Settings(_env_file=None, fake_social=True)  # type: ignore[call-arg]
    connector = RedditConnector(settings)
    search = await connector.search("pgvector", limit=10)
    trending = await connector.trending(pillar="databases", limit=10)
    assert search and search[0].source_type == "reddit"
    assert trending and trending[0].engagement["score"] >= 1
