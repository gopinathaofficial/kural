from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

from kural.voice.qa import clip_qa


def _write(path: Path, samples: np.ndarray, rate: int = 24000) -> None:
    pcm = np.clip(samples, -1.0, 1.0)
    data = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(data.tobytes())


def test_clean_wav_passes(tmp_path: Path) -> None:
    rate = 24000
    t = np.arange(int(rate * 8.0)) / rate
    tone = 0.25 * np.sin(2 * math.pi * 180 * t)
    envelope = np.ones_like(t)
    envelope[int(rate * 6.0) :] = 0.02
    samples = tone * envelope
    path = tmp_path / "clean.wav"
    _write(path, samples, rate)
    result = clip_qa(path)
    assert result.ok, result.reasons
    assert result.score > 0.5


def test_too_short_rejected(tmp_path: Path) -> None:
    rate = 24000
    t = np.arange(int(rate * 1.0)) / rate
    samples = 0.2 * np.sin(2 * math.pi * 180 * t)
    path = tmp_path / "short.wav"
    _write(path, samples, rate)
    result = clip_qa(path)
    assert result.ok is False
    assert "duration" in result.reasons


def test_clipped_rejected(tmp_path: Path) -> None:
    rate = 24000
    samples = np.ones(int(rate * 8.0))
    path = tmp_path / "clipped.wav"
    _write(path, samples, rate)
    result = clip_qa(path)
    assert result.ok is False
    assert "clipping" in result.reasons or "peak" in result.reasons


def test_noisy_rejected(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    samples = rng.normal(0.0, 0.2, int(24000 * 8.0))
    path = tmp_path / "noisy.wav"
    _write(path, samples)
    result = clip_qa(path)
    assert result.ok is False
    assert "snr" in result.reasons
