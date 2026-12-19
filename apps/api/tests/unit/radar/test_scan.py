import pytest

from kural.config import Settings
from kural.llm.fake import FakeLLM
from kural.radar.scan import MemoryStore, scan


def _score_payload() -> dict[str, object]:
    items = []
    for index in range(10):
        items.append(
            {
                "title": f"Idea {index}",
                "summary": "A scored candidate",
                "pillar": "ai_ml",
                "novelty": 7,
                "pillar_fit": 8,
                "hook": 7,
                "evergreen": 6,
                "total": 7.0,
            }
        )
    return {"items": items}


@pytest.mark.asyncio
async def test_scan_creates_ideas_and_merges_near_duplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KURAL_FAKE_SOCIAL", "1")
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    from kural.config import get_settings

    get_settings.cache_clear()
    settings = Settings(_env_file=None, fake_social=True, fake_gpu=True, fake_llm=True)  # type: ignore[call-arg]
    store = MemoryStore()
    llm = FakeLLM({"radar_score": _score_payload(), "default": _score_payload()})
    result = await scan(
        ["ai_ml", "databases", "frontend"],
        settings=settings,
        store=store,
        reasoner=llm,
    )
    source_types = {source["source_type"] for idea in store.ideas for source in idea.sources}
    assert result.created >= 10
    assert len(source_types) >= 5
    duplicate_sources = [
        idea
        for idea in store.ideas
        if len({item["source_type"] for item in idea.sources}) >= 2
        and any("pgvector vs dedicated" in item["title"].lower() for item in idea.sources)
    ]
    assert result.merged >= 1
    assert duplicate_sources
    get_settings.cache_clear()
