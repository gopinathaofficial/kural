from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.youtube import YoutubeConnector

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "youtube"


@pytest.mark.asyncio
@respx.mock
async def test_youtube_search_and_trending() -> None:
    settings = Settings(_env_file=None, fake_social=False, yt_api_key="test-key")  # type: ignore[call-arg]
    respx.get("https://www.googleapis.com/youtube/v3/search").mock(
        return_value=Response(200, text=(FIXTURE / "search_api.json").read_text(encoding="utf-8"))
    )
    respx.get("https://www.googleapis.com/youtube/v3/videos").mock(
        return_value=Response(200, text=(FIXTURE / "videos_api.json").read_text(encoding="utf-8"))
    )
    connector = YoutubeConnector(settings)
    docs = await connector.search("vector db", limit=5)
    assert docs[0].engagement["views"] == 150000
    trending = await connector.trending(limit=5)
    assert trending[0].source_type == "youtube"
