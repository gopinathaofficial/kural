"""Embed texts with GpuClient, FakeGPU hash fallback, or CPU fastembed."""

from __future__ import annotations

import hashlib
import math

from kural.config import get_settings
from kural.gpu.client import GpuClient

DIM = 384


def hash_embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    tokens = [tok for tok in text.lower().split() if tok]
    if not tokens:
        tokens = ["empty"]
    for token in tokens:
        digest = hashlib.sha256(token.encode()).digest()
        idx = int.from_bytes(digest[:2], "big") % DIM
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(value * value for value in vec)) or 1.0
    return [value / norm for value in vec]


def cosine(left: list[float], right: list[float]) -> float:
    if not left or not right:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=False))
    na = math.sqrt(sum(a * a for a in left)) or 1.0
    nb = math.sqrt(sum(b * b for b in right)) or 1.0
    return dot / (na * nb)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    try:
        vectors = await GpuClient().embed(texts)
        if vectors:
            return vectors
    except Exception:
        pass
    if not settings.fake_gpu:
        try:
            from fastembed import TextEmbedding

            model = TextEmbedding(model_name=settings.embed_model)
            return [list(map(float, row)) for row in model.embed(texts)]
        except Exception:
            pass
    return [hash_embed(text) for text in texts]
