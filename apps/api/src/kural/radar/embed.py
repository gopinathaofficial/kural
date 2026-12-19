"""Embed texts with gpu-worker, FakeGPU hash fallback, or CPU fastembed."""

from __future__ import annotations

import hashlib
import math

import httpx

from kural.config import get_settings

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
    gpu_client = None
    try:
        from kural.gpu.client import GpuClient

        gpu_client = GpuClient()
        embed = getattr(gpu_client, "embed", None)
        if callable(embed) and not settings.fake_gpu:
            result = embed(texts)
            if hasattr(result, "__await__"):
                result = await result
            if isinstance(result, list) and result:
                return result
    except Exception:
        pass
    if not settings.fake_gpu:
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{settings.gpu_url.rstrip('/')}/embed",
                    json={"texts": texts, "model": settings.embed_model},
                )
                response.raise_for_status()
                payload = response.json()
            vectors = payload.get("embeddings") or payload.get("vectors") or payload
            if isinstance(vectors, list) and vectors and isinstance(vectors[0], list):
                return vectors
        except Exception:
            pass
    try:
        from fastembed import TextEmbedding

        model = TextEmbedding(model_name=settings.embed_model)
        return [list(map(float, row)) for row in model.embed(texts)]
    except Exception:
        return [hash_embed(text) for text in texts]
