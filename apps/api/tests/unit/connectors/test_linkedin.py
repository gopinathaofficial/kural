import pytest

from kural.config import Settings
from kural.connectors.linkedin import LinkedInConnector


@pytest.mark.asyncio
async def test_linkedin_search_fake() -> None:
    settings = Settings(_env_file=None, fake_social=True)  # type: ignore[call-arg]
    docs = await LinkedInConnector(settings).search("system design", limit=5)
    assert docs[0].source_type == "linkedin"
    with pytest.raises(NotImplementedError):
        await LinkedInConnector(settings).trending()
