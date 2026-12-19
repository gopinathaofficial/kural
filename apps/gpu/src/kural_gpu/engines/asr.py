"""ASR engine server: WhisperX transcription and alignment over a unix socket.

Protocol (engine, proxied by the gateway as /asr/*):
  GET  /health
  POST /transcribe  {path, language?:"en", word_timestamps:true}
       -> {segments:[{start,end,text,words:[{w,start,end,score}]}], language}
  POST /align       {path, text}
       -> {words:[{w,start,end}]}

Start: python -m kural_gpu.engines.asr --socket /tmp/asr.sock
Paths are relative to DATA_DIR (default /data).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
app = FastAPI(title="Kural ASR", version="0.1.0")

_model: Any = None
_align: dict[str, tuple[Any, Any]] = {}
_model_name = "large-v3-turbo"


class TranscribeIn(BaseModel):
    path: str
    language: str | None = "en"
    word_timestamps: bool = True


class AlignIn(BaseModel):
    path: str
    text: str = Field(min_length=1)


def _resolve(path: str) -> Path:
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    rooted = DATA_DIR / path
    if rooted.is_file():
        return rooted
    raise HTTPException(404, f"audio not found: {path}")


def _allow_whisperx_checkpoints() -> None:
    """PyTorch 2.6 defaults torch.load to weights_only=True, which breaks pyannote VAD."""
    import torch

    if getattr(torch.load, "_kural_patched", False):
        return
    original = torch.load

    def _load(*args: Any, **kwargs: Any) -> Any:
        kwargs["weights_only"] = False
        return original(*args, **kwargs)

    _load._kural_patched = True  # type: ignore[attr-defined]
    torch.load = _load  # type: ignore[assignment]


def _load_model() -> Any:
    global _model, _model_name
    if _model is not None:
        return _model
    _allow_whisperx_checkpoints()
    import whisperx

    device = "cuda"
    try:
        _model = whisperx.load_model(_model_name, device=device, compute_type="float16")
    except Exception:
        _model_name = "large-v3"
        _model = whisperx.load_model(_model_name, device=device, compute_type="float16")
    return _model


def _align_model(language: str) -> tuple[Any, Any]:
    if language in _align:
        return _align[language]
    import whisperx

    pair = whisperx.load_align_model(language_code=language, device="cuda")
    _align[language] = pair
    return pair


def _words_from(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for segment in segments:
        for item in segment.get("words") or []:
            token = str(item.get("word") or item.get("w") or "").strip()
            if not token:
                continue
            words.append(
                {
                    "w": token,
                    "start": float(item.get("start") or 0.0),
                    "end": float(item.get("end") or 0.0),
                    "score": float(item.get("score") or item.get("probability") or 0.0),
                }
            )
    return words


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": "asr", "model": _model_name}


@app.post("/transcribe")
@app.post("/asr/transcribe")
def transcribe(body: TranscribeIn) -> dict[str, Any]:
    import whisperx

    audio_path = _resolve(body.path)
    model = _load_model()
    audio = whisperx.load_audio(str(audio_path))
    language = body.language or "en"
    result = model.transcribe(audio, language=language)
    segments_in = list(result.get("segments") or [])
    lang = str(result.get("language") or language)
    if body.word_timestamps:
        align_model, metadata = _align_model(lang)
        aligned = whisperx.align(
            segments_in, align_model, metadata, audio, "cuda", return_char_alignments=False
        )
        segments_in = list(aligned.get("segments") or segments_in)
    segments: list[dict[str, Any]] = []
    for segment in segments_in:
        words = []
        for item in segment.get("words") or []:
            token = str(item.get("word") or item.get("w") or "").strip()
            if not token:
                continue
            words.append(
                {
                    "w": token,
                    "start": float(item.get("start") or 0.0),
                    "end": float(item.get("end") or 0.0),
                    "score": float(item.get("score") or 0.0),
                }
            )
        segments.append(
            {
                "start": float(segment.get("start") or 0.0),
                "end": float(segment.get("end") or 0.0),
                "text": str(segment.get("text") or "").strip(),
                "words": words,
            }
        )
    return {"segments": segments, "language": lang}


@app.post("/align")
@app.post("/asr/align")
def align(body: AlignIn) -> dict[str, Any]:
    import whisperx

    audio_path = _resolve(body.path)
    audio = whisperx.load_audio(str(audio_path))
    language = "en"
    align_model, metadata = _align_model(language)
    duration = float(len(audio) / 16000.0) if hasattr(audio, "__len__") else 0.0
    segments = [{"start": 0.0, "end": duration, "text": body.text}]
    aligned = whisperx.align(
        segments, align_model, metadata, audio, "cuda", return_char_alignments=False
    )
    words = [
        {k: item[k] for k in ("w", "start", "end")}
        for item in _words_from(aligned.get("segments") or [])
    ]
    return {"words": words}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", default="")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host="127.0.0.1", port=args.port or 7101, log_level="info")


if __name__ == "__main__":
    main()
