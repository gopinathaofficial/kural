"""Embedding engine: BAAI/bge-small-en-v1.5, 384-d normalised vectors.

Start: python -m kural_gpu.engines.embed --socket /tmp/embed.sock
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from kural_gpu.engines.base import serve

app = FastAPI(title="Kural Embed", version="0.1.0")
_MODEL: Any = None


class EmbedIn(BaseModel):
    texts: list[str]


def _model() -> Any:
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    from sentence_transformers import SentenceTransformer

    _MODEL = SentenceTransformer("BAAI/bge-small-en-v1.5")
    return _MODEL


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": "embed"}


@app.post("/embed")
def embed(body: EmbedIn) -> dict[str, Any]:
    model = _model()
    vectors = model.encode(body.texts, normalize_embeddings=True)
    return {"vectors": [list(map(float, row)) for row in vectors]}


def main() -> None:
    serve(app, 7103)


if __name__ == "__main__":
    main()
