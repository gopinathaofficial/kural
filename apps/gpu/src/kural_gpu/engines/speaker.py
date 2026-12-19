"""ECAPA speaker embeddings and cosine similarity (voice venv)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

_ENCODER: Any = None


def _encoder() -> Any:
    global _ENCODER
    if _ENCODER is not None:
        return _ENCODER
    from speechbrain.inference.speaker import EncoderClassifier

    _ENCODER = EncoderClassifier.from_hparams(
        source="speechbrain/spkrec-ecapa-voxceleb",
        run_opts={"device": "cuda"},
    )
    return _ENCODER


def embed_file(path: Path) -> list[float]:
    import torch
    import torchaudio

    wav, sr = torchaudio.load(str(path))
    if wav.shape[0] > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
    encoder = _encoder()
    with torch.inference_mode():
        vec = encoder.encode_batch(wav)
    flat = vec.squeeze().detach().cpu().float().tolist()
    if isinstance(flat, float):
        return [flat]
    return [float(x) for x in flat]


def cosine(a: list[float], b: list[float]) -> float:
    import math

    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(dot / (na * nb))


def similarity(a_path: Path, b_paths: list[Path]) -> list[float]:
    ref = embed_file(a_path)
    return [cosine(ref, embed_file(path)) for path in b_paths]
