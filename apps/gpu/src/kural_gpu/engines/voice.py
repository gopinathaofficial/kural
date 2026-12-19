"""Voice engine: Chatterbox synthesis, enroll, denoise, and speaker similarity.

Start: python -m kural_gpu.engines.voice --socket /tmp/voice.sock
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from kural_gpu.engines.base import resolve_data_path, serve
from kural_gpu.engines.denoise import denoise_file
from kural_gpu.engines.speaker import embed_file, similarity
from kural_gpu.protocol import DEFAULT_EMOTION_PARAMS

app = FastAPI(title="Kural Voice", version="0.1.0")

_MODEL: Any = None
_BACKEND = "unloaded"


class EnrollSample(BaseModel):
    path: str
    emotion: str = "neutral"


class EnrollIn(BaseModel):
    profile_id: str
    samples: list[EnrollSample]


class SynthParams(BaseModel):
    exaggeration: float = 0.45
    cfg_weight: float = 0.5
    temperature: float = 0.7
    speed: float = 1.0


class SynthSegment(BaseModel):
    text: str
    emotion: str = "neutral"
    ref_path: str | None = None
    params: SynthParams = Field(default_factory=SynthParams)


class SynthesizeIn(BaseModel):
    profile: dict[str, Any] = Field(default_factory=dict)
    segments: list[SynthSegment]
    out_dir: str
    priority: int = 2


class DenoiseIn(BaseModel):
    in_path: str
    out_path: str


class SimilarityIn(BaseModel):
    a_path: str
    b_paths: list[str]


def _load_model() -> Any:
    global _MODEL, _BACKEND
    if _MODEL is not None:
        return _MODEL
    device = "cuda" if os.environ.get("KURAL_VOICE_DEVICE", "cuda") == "cuda" else "cpu"
    try:
        import perth

        if getattr(perth, "PerthImplicitWatermarker", None) is None:
            perth.PerthImplicitWatermarker = perth.DummyWatermarker
        from chatterbox.tts import ChatterboxTTS

        _MODEL = ChatterboxTTS.from_pretrained(device=device)
        _BACKEND = "chatterbox"
        return _MODEL
    except Exception as chatter_exc:
        try:
            from f5_tts.api import F5TTS

            _MODEL = F5TTS()
            _BACKEND = "f5-tts"
            return _MODEL
        except Exception as f5_exc:
            raise RuntimeError(
                f"Chatterbox load failed ({chatter_exc}); F5-TTS fallback failed ({f5_exc})"
            ) from f5_exc


def _save_wav(wav: Any, sample_rate: int, path: Path, speed: float) -> float:
    import numpy as np
    import torch
    import torchaudio

    if isinstance(wav, torch.Tensor):
        tensor = wav
    else:
        tensor = torch.tensor(np.asarray(wav), dtype=torch.float32)
    if tensor.ndim == 1:
        tensor = tensor.unsqueeze(0)
    if speed and abs(speed - 1.0) > 1e-3:
        import librosa

        audio = tensor.squeeze(0).detach().cpu().numpy()
        stretched = librosa.effects.time_stretch(audio, rate=float(speed))
        tensor = torch.tensor(stretched, dtype=torch.float32).unsqueeze(0)
    target_sr = 44100
    if sample_rate != target_sr:
        tensor = torchaudio.functional.resample(tensor, sample_rate, target_sr)
    path.parent.mkdir(parents=True, exist_ok=True)
    torchaudio.save(str(path), tensor.cpu(), target_sr)
    return float(tensor.shape[-1] / target_sr)


def _generate(text: str, ref_path: str | None, params: SynthParams) -> tuple[Any, int]:
    model = _load_model()
    if _BACKEND == "chatterbox":
        kwargs: dict[str, Any] = {
            "exaggeration": float(params.exaggeration),
            "cfg_weight": float(params.cfg_weight),
            "temperature": float(params.temperature),
        }
        if ref_path:
            kwargs["audio_prompt_path"] = ref_path
        wav = model.generate(text, **kwargs)
        return wav, int(getattr(model, "sr", 24000))
    wav, sr, _ = model.infer(ref_file=ref_path or "", gen_text=text)
    return wav, int(sr)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": "voice", "backend": _BACKEND}


@app.post("/enroll")
@app.post("/voice/enroll")
def enroll(body: EnrollIn) -> dict[str, Any]:
    embeddings: dict[str, list[float]] = {}
    for sample in body.samples:
        path = resolve_data_path(sample.path)
        embeddings[sample.path] = embed_file(path)
    return {"ok": True, "embeddings": embeddings, "profile_id": body.profile_id}


@app.post("/synthesize")
@app.post("/voice/synthesize")
def synthesize(body: SynthesizeIn) -> dict[str, Any]:
    if not body.segments:
        raise HTTPException(400, "segments required")
    out_dir = resolve_data_path(body.out_dir, must_exist=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, Any]] = []
    profile_params = body.profile.get("emotion_params") if isinstance(body.profile, dict) else None
    for index, segment in enumerate(body.segments):
        emotion_defaults = DEFAULT_EMOTION_PARAMS.get(
            segment.emotion, DEFAULT_EMOTION_PARAMS["neutral"]
        )
        defaults = dict(emotion_defaults)
        stored = profile_params.get(segment.emotion) if isinstance(profile_params, dict) else None
        if isinstance(stored, dict):
            defaults.update({k: float(v) for k, v in stored.items() if k in defaults})
        params = segment.params
        merged = SynthParams(
            exaggeration=params.exaggeration if params.exaggeration else defaults["exaggeration"],
            cfg_weight=params.cfg_weight if params.cfg_weight else defaults["cfg_weight"],
            temperature=params.temperature if params.temperature else defaults["temperature"],
            speed=params.speed if params.speed else defaults["speed"],
        )
        if segment.params.exaggeration == 0.45 and segment.emotion != "neutral":
            merged.exaggeration = defaults["exaggeration"]
            merged.cfg_weight = defaults["cfg_weight"]
            merged.temperature = defaults["temperature"]
            merged.speed = defaults["speed"]
        ref = None
        if segment.ref_path:
            ref = str(resolve_data_path(segment.ref_path))
        wav, sr = _generate(segment.text, ref, merged)
        out_path = out_dir / f"seg-{index:03d}.wav"
        duration = _save_wav(wav, sr, out_path, merged.speed)
        files.append({"path": str(out_path), "duration_s": duration})
    return {"files": files, "sample_rate": 44100}


@app.post("/denoise")
@app.post("/audio/denoise")
def denoise(body: DenoiseIn) -> dict[str, Any]:
    src = resolve_data_path(body.in_path)
    dest = resolve_data_path(body.out_path, must_exist=False)
    snr_before, snr_after = denoise_file(src, dest)
    return {"out_path": str(dest), "snr_before": snr_before, "snr_after": snr_after}


@app.post("/similarity")
@app.post("/speaker/similarity")
def speaker_similarity(body: SimilarityIn) -> dict[str, Any]:
    a_path = resolve_data_path(body.a_path)
    b_paths = [resolve_data_path(path) for path in body.b_paths]
    return {"scores": similarity(a_path, b_paths)}


def main() -> None:
    serve(app, 7102)


if __name__ == "__main__":
    main()
