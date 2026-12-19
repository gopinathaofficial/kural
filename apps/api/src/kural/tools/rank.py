"""Chunk extracted text and rank chunks with BM25."""

from __future__ import annotations

from pydantic import BaseModel
from rank_bm25 import BM25Okapi

# Whitespace words stand in for tokens. Tech prose is close to one token per word.
DEFAULT_CHUNK_TOKENS = 800
DEFAULT_OVERLAP = 80


class RankedChunk(BaseModel):
    text: str
    score: float
    index: int


def chunk_text(
    text: str,
    *,
    size: int = DEFAULT_CHUNK_TOKENS,
    overlap: int = DEFAULT_OVERLAP,
) -> list[str]:
    """Split ``text`` into overlapping windows of about ``size`` tokens."""
    words = text.split()
    if not words:
        return []
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if len(words) <= size:
        return [" ".join(words)]
    step = max(1, size - max(0, overlap))
    chunks: list[str] = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
        start += step
    return chunks


def rank_chunks(query: str, chunks: list[str], *, k: int = 6) -> list[RankedChunk]:
    """Return the top ``k`` chunks for ``query`` using BM25."""
    if k <= 0 or not chunks:
        return []
    tokenized = [_tokens(chunk) for chunk in chunks]
    if not any(tokenized):
        return [
            RankedChunk(text=chunk, score=0.0, index=index)
            for index, chunk in enumerate(chunks[:k])
        ]
    bm25 = BM25Okapi(tokenized)
    scores = bm25.get_scores(_tokens(query))
    order = sorted(range(len(chunks)), key=lambda i: float(scores[i]), reverse=True)
    return [RankedChunk(text=chunks[i], score=float(scores[i]), index=i) for i in order[:k]]


def _tokens(text: str) -> list[str]:
    return [part for part in text.lower().split() if part]
