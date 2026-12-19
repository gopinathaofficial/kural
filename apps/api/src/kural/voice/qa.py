"""Clip QA for enrollment samples."""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ClipQA:
    ok: bool
    score: float
    reasons: list[str]
    duration_s: float
    peak_dbfs: float
    snr_db: float
    silence_ratio: float
    clipped: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "score": self.score,
            "reasons": self.reasons,
            "duration_s": self.duration_s,
            "peak_dbfs": self.peak_dbfs,
            "snr_db": self.snr_db,
            "silence_ratio": self.silence_ratio,
            "clipped": self.clipped,
        }


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    if width == 2:
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
    elif width == 1:
        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    else:
        data = np.frombuffer(frames, dtype=np.int32).astype(np.float64) / 2147483648.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def clip_qa(path: str | Path) -> ClipQA:
    samples, rate = _read_wav(Path(path))
    reasons: list[str] = []
    duration = float(samples.size / rate) if rate else 0.0
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    peak_dbfs = 20.0 * math.log10(peak + 1e-12)
    clipped_ratio = float(np.mean(np.abs(samples) >= 0.999)) if samples.size else 0.0
    clipped = clipped_ratio >= 0.001
    frame = max(1, int(rate * 0.02))
    energies: list[float] = []
    for start in range(0, max(1, samples.size - frame), frame):
        chunk = samples[start : start + frame]
        energies.append(float(np.sqrt(np.mean(chunk * chunk) + 1e-12)))
    arr = np.asarray(energies) if energies else np.asarray([0.0])
    speech = arr[arr >= np.percentile(arr, 80)]
    noise = arr[arr <= np.percentile(arr, 20)]
    rms_s = float(np.mean(speech)) if speech.size else 0.0
    rms_n = float(np.mean(noise)) if noise.size else 1e-12
    snr_db = float(20.0 * math.log10((rms_s + 1e-12) / (rms_n + 1e-12)))
    peak_energy = float(np.max(arr)) if arr.size else 0.0
    silence_cut = max(peak_energy * 0.08, 0.005)
    silence_ratio = float(np.mean(arr < silence_cut)) if arr.size else 1.0

    if duration < 6.0 or duration > 20.0:
        reasons.append("duration")
    if peak_dbfs > -1.0:
        reasons.append("peak")
    if clipped:
        reasons.append("clipping")
    if snr_db < 20.0:
        reasons.append("snr")
    if silence_ratio > 0.35:
        reasons.append("silence")

    score = 1.0
    score -= 0.25 if "duration" in reasons else 0.0
    score -= 0.2 if "peak" in reasons or "clipping" in reasons else 0.0
    score -= 0.25 if "snr" in reasons else 0.0
    score -= 0.2 if "silence" in reasons else 0.0
    score = max(0.0, min(1.0, score))
    return ClipQA(
        ok=not reasons,
        score=score,
        reasons=reasons,
        duration_s=duration,
        peak_dbfs=peak_dbfs,
        snr_db=snr_db,
        silence_ratio=silence_ratio,
        clipped=clipped,
    )
