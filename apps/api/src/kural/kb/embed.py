"""Embed text on the GPU, or by keyword overlap when the GPU is unavailable."""

from __future__ import annotations

import hashlib
import logging
import math
import re

DIM = 384
KEYWORD = "keyword"
_TOKEN = re.compile(r"[a-z0-9_]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def keyword_embed(text: str, dim: int = DIM) -> list[float]:
    vec = [0.0] * dim
    for token in tokenize(text):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        vec[index] += 1.0
        index2 = int.from_bytes(digest[4:8], "little") % dim
        vec[index2] += 0.5
    return _l2(vec)


def cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    na = math.sqrt(sum(a * a for a in left))
    nb = math.sqrt(sum(b * b for b in right))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _l2(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vec))
    if norm == 0.0:
        return vec
    return [value / norm for value in vec]


async def embed_with_name(texts: list[str]) -> tuple[list[list[float]], str]:
    """Return the vectors and which embedder made them. Store the two together."""
    from kural.config import get_settings
    from kural.gpu.client import GpuClient

    settings = get_settings()
    if texts and not settings.fake_gpu:
        try:
            vectors = await GpuClient().embed(texts)
            if len(vectors) == len(texts):
                return vectors, settings.embed_model
        except Exception:
            logging.getLogger(__name__).warning("GPU embedder unavailable; using keywords")
    return [keyword_embed(text) for text in texts], KEYWORD
