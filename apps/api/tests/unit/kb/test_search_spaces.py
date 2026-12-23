"""Chunks saved by different embedders are searched separately, never compared directly."""

import pytest
from sqlalchemy import text

from kural.db.models import KbChunk, KbDocument
from kural.kb import search
from kural.kb.embed import KEYWORD, keyword_embed

GPU = "gpu-model"


def _axis(index: int) -> list[float]:
    return [1.0 if i == index else 0.0 for i in range(384)]


@pytest.fixture
def library(db_session, monkeypatch):
    db_session.execute(text("DELETE FROM kb_chunks"))
    db_session.execute(text("DELETE FROM kb_documents"))
    db_session.add(KbDocument(id="d", kind="file", title="Notes", source="s", path=None, meta={}))
    db_session.flush()
    rows = [("meaning", "Readers never block writers", _axis(3), GPU),
            ("other", "Bananas are yellow", _axis(9), GPU),
            ("words", "postgres vacuum reclaims tuples",
             keyword_embed("postgres vacuum reclaims tuples"), KEYWORD)]
    for order, (key, body, vector, embedder) in enumerate(rows):
        db_session.add(KbChunk(id=key, doc_id="d", ord=order, text=body, embedding=vector,
                               embedder=embedder))
    db_session.commit()

    async def fake(texts):
        return [_axis(3) for _ in texts], GPU

    monkeypatch.setattr(search, "embed_with_name", fake)
    return db_session


async def test_both_kinds_of_chunk_are_found(library):
    for hits in (await search.kb_search("postgres vacuum", 2, session=library),
                 search.top_chunks_for_topic(library, "postgres vacuum", k=2)):
        assert {hit["id"] for hit in hits} == {"meaning", "words"}


async def test_copilot_searches_everything(library):
    from kural.copilot.tools import kb_search

    hits = await kb_search(library, "postgres vacuum")
    assert hits[0]["title"] == "Notes" and "words" in {hit["id"] for hit in hits}
