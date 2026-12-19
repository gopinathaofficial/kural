import pytest

from kural.config import Settings
from kural.connectors.web import WebConnector


@pytest.mark.asyncio
async def test_web_search_fake_social() -> None:
    settings = Settings(_env_file=None, fake_social=True)  # type: ignore[call-arg]
    docs = await WebConnector(settings).search("vector", limit=5)
    assert docs[0].source_type == "web"
    with pytest.raises(NotImplementedError):
        await WebConnector(settings).trending()
