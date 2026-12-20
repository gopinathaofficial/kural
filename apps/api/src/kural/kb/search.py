"""pgvector cosine search over knowledge-base chunks."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import KbChunk, KbDocument
from kural.kb.embed import cosine, keyword_embed
from kural.kb.ingest import embed_chunks
from kural.studio_links import kb_excluded


async def kb_search(
    query: str,
    k: int = 6,
    *,
    session: Session | None = None,
    chunks: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    vectors = await embed_chunks([query])
    query_vec = vectors[0] if vectors else keyword_embed(query)
    if chunks is not None:
        return _rank_memory(query_vec, chunks, k)
    if session is None:
        return []
    try:
        stmt = (
            select(KbChunk, KbDocument)
            .join(KbDocument, KbDocument.id == KbChunk.doc_id)
            .where(KbChunk.embedding.is_not(None))
            .order_by(KbChunk.embedding.cosine_distance(query_vec))
            .limit(max(k * 4, k))
        )
        rows = [(chunk, doc) for chunk, doc in session.execute(stmt) if not kb_excluded(doc)]
        return [_hit(chunk, doc) for chunk, doc in rows[:k]]
    except Exception:
        session.rollback()
        return _search_python(session, query_vec, k)


def _search_python(session: Session, query_vec: list[float], k: int) -> list[dict[str, Any]]:
    stmt = select(KbChunk, KbDocument).join(KbDocument, KbDocument.id == KbChunk.doc_id)
    scored: list[tuple[float, KbChunk, KbDocument]] = []
    for chunk, doc in session.execute(stmt):
        if kb_excluded(doc):
            continue
        embedding = list(chunk.embedding or keyword_embed(chunk.text))
        scored.append((cosine(query_vec, embedding), chunk, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [_hit(chunk, doc, score=score) for score, chunk, doc in scored[:k]]


def _rank_memory(
    query_vec: list[float], chunks: list[dict[str, Any]], k: int
) -> list[dict[str, Any]]:
    scored: list[tuple[float, dict[str, Any]]] = []
    for chunk in chunks:
        embedding = chunk.get("embedding")
        vector = (
            list(embedding)
            if isinstance(embedding, list)
            else keyword_embed(str(chunk.get("text") or ""))
        )
        scored.append((cosine(query_vec, vector), chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    hits: list[dict[str, Any]] = []
    for score, chunk in scored[:k]:
        hits.append({**chunk, "score": score})
    return hits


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


def top_chunks_for_topic(
    session: Session, topic: str, k: int = 6, project_id: str | None = None
) -> list[dict[str, Any]]:
    """Synchronous helper used by the pack context node."""
    query_vec = keyword_embed(topic)
    try:
        stmt = (
            select(KbChunk, KbDocument)
            .join(KbDocument, KbDocument.id == KbChunk.doc_id)
            .where(KbChunk.embedding.is_not(None))
            .order_by(KbChunk.embedding.cosine_distance(query_vec))
            .limit(max(k * 4, k))
        )
        hits = [
            _hit(chunk, doc)
            for chunk, doc in session.execute(stmt)
            if not kb_excluded(doc, project_id)
        ]
        return hits[:k]
    except Exception:
        session.rollback()
        return [
            hit
            for hit in _search_python(session, query_vec, max(k * 4, k))
            if not _hit_excluded(session, hit, project_id)
        ][:k]


def _hit_excluded(session: Session, hit: dict[str, Any], project_id: str | None) -> bool:
    doc_id = hit.get("doc_id")
    if not isinstance(doc_id, str):
        return False
    doc = session.get(KbDocument, doc_id)
    return bool(doc is not None and kb_excluded(doc, project_id))
