from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.hf_papers import HfPapersConnector

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "hf_papers"


@pytest.mark.asyncio
@respx.mock
async def test_hf_papers_search_and_trending() -> None:
    respx.get("https://huggingface.co/api/daily_papers").mock(
        return_value=Response(200, text=(FIXTURE / "daily_api.json").read_text(encoding="utf-8"))
    )
    settings = Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]
    connector = HfPapersConnector(settings)
    trending = await connector.trending(limit=5)
    assert trending[0].engagement["upvotes"] == 91
    docs = await connector.search("retrieval", limit=5)
    assert docs[0].source_type == "hf_papers"
