import pytest

from kural.config import Settings
from kural.radar.releases import MemoryReleaseStore, watch_releases


@pytest.mark.asyncio
async def test_new_tag_creates_one_idea_and_second_poll_creates_none() -> None:
    settings = Settings(_env_file=None, fake_social=True)  # type: ignore[call-arg]
    store = MemoryReleaseStore()
    latest = {
        "facebook/react": {
            "tag_name": "v20.1.0",
            "name": "React 20.1",
            "html_url": "https://github.com/facebook/react/releases/tag/v20.1.0",
        }
    }
    first = await watch_releases(settings=settings, store=store, latest=latest)
    second = await watch_releases(settings=settings, store=store, latest=latest)
    assert first == 1
    assert second == 0
    assert len(store.ideas) == 1
    assert store.ideas[0]["kind"] == "release"
