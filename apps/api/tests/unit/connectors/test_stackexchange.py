from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.stackexchange import StackExchangeConnector

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "stackoverflow"


@pytest.mark.asyncio
@respx.mock
async def test_stackexchange_search() -> None:
    respx.get("https://api.stackexchange.com/2.3/search/advanced").mock(
        return_value=Response(200, text=(FIXTURE / "search_api.json").read_text(encoding="utf-8"))
    )
    settings = Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]
    docs = await StackExchangeConnector(settings).search("hnsw", limit=5)
    assert docs[0].engagement["score"] == 55
    assert docs[0].engagement["answers"] == 4
    assert docs[0].published_at is not None
    with pytest.raises(NotImplementedError):
        await StackExchangeConnector(settings).trending()
