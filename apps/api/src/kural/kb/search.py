"""Search knowledge-base chunks, comparing only vectors made by the same embedder."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import KbChunk, KbDocument
from kural.kb.embed import KEYWORD, cosine, embed_with_name, keyword_embed
from kural.studio_links import kb_excluded

_BLEND = 60  # reciprocal rank fusion: scores from two embedders are never compared directly


async def kb_search(
    query: str,
    k: int = 6,
    *,
    session: Session | None = None,
    chunks: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if chunks is not None:
        vectors, _ = await embed_with_name([query])
        return _rank_memory(vectors[0], chunks, k)
    if session is None:
        return []
    return _search(session, await _query_vectors(query), k)


def top_chunks_for_topic(
    session: Session, topic: str, k: int = 6, project_id: str | None = None
) -> list[dict[str, Any]]:
    """Synchronous search for code that may already be inside an event loop."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        vectors = pool.submit(lambda: asyncio.run(_query_vectors(topic))).result()
    return _search(session, vectors, k, project_id)


async def _query_vectors(query: str) -> dict[str, list[float]]:
    vectors, name = await embed_with_name([query])
    return {name: vectors[0], KEYWORD: keyword_embed(query)}


def _search(
    session: Session, queries: dict[str, list[float]], k: int, project_id: str | None = None
) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    scores: dict[str, float] = {}
    for name, vector in queries.items():
        rank = 0
        for chunk, doc, score in _nearest(session, name, vector, max(k * 4, 24)):
            if kb_excluded(doc, project_id) or (name == KEYWORD and score <= 0):
                continue
            rank += 1
            found[chunk.id] = _hit(chunk, doc, score)
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1 / (_BLEND + rank)
    ordered = sorted(found, key=lambda key: scores[key], reverse=True)
    return [found[key] for key in ordered[:k]]


def _nearest(
    session: Session, embedder: str, vector: list[float], limit: int
) -> list[tuple[KbChunk, KbDocument, float]]:
    base = (
        select(KbChunk, KbDocument)
        .join(KbDocument, KbDocument.id == KbChunk.doc_id)
        .where(KbChunk.embedding.is_not(None), KbChunk.embedder == embedder)
    )
    if session.get_bind().dialect.name == "postgresql":
        distance = KbChunk.embedding.cosine_distance(vector)
        rows = session.execute(base.add_columns(distance).order_by(distance).limit(limit)).all()
        return [(chunk, doc, 1 - float(gap)) for chunk, doc, gap in rows]
    scored = [
        (chunk, doc, cosine(vector, list(chunk.embedding or [])))
        for chunk, doc in session.execute(base).all()
    ]
    return sorted(scored, key=lambda item: item[2], reverse=True)[:limit]


def _rank_memory(
    query_vec: Sequence[float], chunks: list[dict[str, Any]], k: int
) -> list[dict[str, Any]]:
    scored: list[tuple[float, dict[str, Any]]] = []
    for chunk in chunks:
        embedding = chunk.get("embedding")
        vector = (
            list(embedding)
            if isinstance(embedding, list)
            else keyword_embed(str(chunk.get("text") or ""))
        )
        scored.append((cosine(list(query_vec), vector), chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [{**chunk, "score": score} for score, chunk in scored[:k]]


def _hit(chunk: KbChunk, doc: KbDocument, score: float | None = None) -> dict[str, Any]:
    return {
        "id": chunk.id,
        "doc_id": chunk.doc_id,
        "ord": chunk.ord,
        "text": chunk.text,
        "title": doc.title,
        "source": doc.source,
        "score": score,
    }
