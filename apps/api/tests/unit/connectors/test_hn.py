from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.hn import HnConnector
from kural.connectors.scoring import engagement_score, recency_score

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "hn"


def _settings(**kwargs: object) -> Settings:
    return Settings(_env_file=None, fake_social=False, **kwargs)  # type: ignore[call-arg]


@pytest.mark.asyncio
@respx.mock
async def test_hn_search_parses_engagement_and_recency() -> None:
    payload = (FIXTURE / "search_api.json").read_text(encoding="utf-8")
    respx.get("https://hn.algolia.com/api/v1/search").mock(return_value=Response(200, text=payload))
    docs = await HnConnector(_settings()).search("vector databases", limit=10)
    assert len(docs) >= 2
    assert docs[0].engagement["points"] == 412
    assert docs[0].engagement["num_comments"] == 88
    assert docs[0].published_at is not None
    assert 0 <= engagement_score(docs[0]) <= 1
    assert 0 < recency_score(docs[0].published_at) <= 1


@pytest.mark.asyncio
@respx.mock
async def test_hn_trending() -> None:
    payload = (FIXTURE / "trending_api.json").read_text(encoding="utf-8")
    respx.get("https://hn.algolia.com/api/v1/search").mock(return_value=Response(200, text=payload))
    docs = await HnConnector(_settings()).trending(limit=5)
    assert docs[0].source_type == "hn"
    assert docs[0].engagement["points"] == 800
