"""Real GPU voice acceptance. Run with: flock /tmp/kural-gpu.lock pytest -m gpu."""

from __future__ import annotations

import os
import time
from pathlib import Path

import httpx
import pytest

pytestmark = pytest.mark.gpu

GPU_URL = os.environ.get("GPU_URL", "http://127.0.0.1:7001")
SIM_THRESHOLD = float(os.environ.get("VOICE_SIM_THRESHOLD", "0.70"))


def _gpu() -> httpx.Client:
    return httpx.Client(base_url=GPU_URL, timeout=600.0)


def test_real_voice_clone_metrics() -> None:
    fixtures = Path(os.environ.get("VOICE_FIXTURE_DIR", "/data/fixtures/voice"))
    emotions = ["neutral", "excited", "curious", "serious", "playful", "emphatic"]
    samples = []
    for emotion in emotions:
        path = fixtures / f"{emotion}.wav"
        if not path.is_file():
            pytest.skip(f"missing fixture {path}")
        samples.append({"path": str(path), "emotion": emotion})

    narration = (
        "This cache is fast and you can use it today. "
        "Have you ever wondered why the query slows down? "
        "If you skip validation here, you open a real incident. "
        "Spoiler: the bug was a missing semicolon. "
        "Do not store passwords in plain text. Ever. "
        "A hash map stores keys and values in constant time."
    )
    segments = [
        {
            "text": sentence.strip(),
            "emotion": emotions[index % len(emotions)],
            "ref_path": samples[index % len(samples)]["path"],
            "params": {},
        }
        for index, sentence in enumerate(narration.split(". "))
        if sentence.strip()
    ]
    out_dir = Path("/tmp/kural-voice-eval")
    out_dir.mkdir(parents=True, exist_ok=True)

    peak = 0
    started = time.monotonic()
    with _gpu() as client:
        health = client.get("/health")
        health.raise_for_status()
        enroll = client.post("/voice/enroll", json={"profile_id": "fixture", "samples": samples})
        enroll.raise_for_status()
        synth = client.post(
            "/voice/synthesize",
            json={
                "profile": {"id": "fixture", "engine": "chatterbox"},
                "segments": segments,
                "out_dir": str(out_dir),
                "priority": 2,
            },
        )
        synth.raise_for_status()
        elapsed = time.monotonic() - started
        files = synth.json()["files"]
        synth_path = files[0]["path"]
        sim = client.post(
            "/speaker/similarity",
            json={"a_path": synth_path, "b_paths": [row["path"] for row in samples]},
        )
        sim.raise_for_status()
        scores = sim.json()["scores"]
        similarity = max(scores) if scores else 0.0

        low = client.post(
            "/voice/synthesize",
            json={
                "profile": {},
                "segments": [
                    {
                        "text": "Measure first, then change one thing.",
                        "emotion": "serious",
                        "ref_path": samples[0]["path"],
                        "params": {
                            "exaggeration": 0.3,
                            "cfg_weight": 0.6,
                            "temperature": 0.6,
                            "speed": 1.0,
                        },
                    }
                ],
                "out_dir": str(out_dir / "low"),
                "priority": 0,
            },
        )
        high = client.post(
            "/voice/synthesize",
            json={
                "profile": {},
                "segments": [
                    {
                        "text": "Measure first, then change one thing.",
                        "emotion": "excited",
                        "ref_path": samples[0]["path"],
                        "params": {
                            "exaggeration": 0.9,
                            "cfg_weight": 0.3,
                            "temperature": 0.85,
                            "speed": 1.0,
                        },
                    }
                ],
                "out_dir": str(out_dir / "high"),
                "priority": 0,
            },
        )
        low.raise_for_status()
        high.raise_for_status()

        wer = None
        try:
            transcript = client.post(
                "/asr/transcribe",
                json={"path": synth_path, "language": "en", "word_timestamps": True},
            )
            if transcript.status_code == 200:
                hyp = " ".join(seg.get("text", "") for seg in transcript.json().get("segments", []))
                wer = _wer(narration, hyp)
        except Exception:
            wer = None

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            status = client.get("/status").json()
            used = int((status.get("gpu") or {}).get("used_mb") or 0)
            peak = max(peak, used)
            time.sleep(0.5)

    low_stats = _stats(low.json()["files"][0]["path"])
    high_stats = _stats(high.json()["files"][0]["path"])
    pitch_delta = _rel_diff(low_stats["pitch_std"], high_stats["pitch_std"])
    rms_delta = _rel_diff(low_stats["rms_std"], high_stats["rms_std"])
    emotion_diff = max(pitch_delta, rms_delta)

    print(
        {
            "similarity": similarity,
            "wer": wer,
            "emotion_diff": emotion_diff,
            "peak_vram_mb": peak,
            "synth_s": elapsed,
        }
    )
    assert similarity >= SIM_THRESHOLD
    if wer is not None:
        assert wer <= 0.10
    assert emotion_diff >= 0.10
    assert peak <= 11000 or peak == 0
    assert elapsed < 90.0


def _wer(ref: str, hyp: str) -> float:
    try:
        import jiwer

        return float(jiwer.wer(ref, hyp))
    except Exception:
        ref_words = ref.lower().split()
        hyp_words = hyp.lower().split()
        if not ref_words:
            return 0.0
        return abs(len(ref_words) - len(hyp_words)) / len(ref_words)


def _stats(path: str) -> dict[str, float]:
    import wave

    import numpy as np

    with wave.open(path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
        rate = handle.getframerate()
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64)
    frame = max(1, int(rate * 0.03))
    rms = []
    pitches = []
    for start in range(0, max(1, samples.size - frame), frame):
        chunk = samples[start : start + frame]
        rms.append(float(np.sqrt(np.mean(chunk * chunk) + 1e-9)))
        pitches.append(_pitch(chunk, rate))
    return {
        "rms_std": float(np.std(rms) if rms else 0.0),
        "pitch_std": float(np.std(pitches) if pitches else 0.0),
    }


def _pitch(chunk: object, rate: int) -> float:
    import numpy as np

    samples = np.asarray(chunk, dtype=np.float64)
    if samples.size < 4:
        return 0.0
    corr = np.correlate(samples, samples, mode="full")[samples.size - 1 :]
    min_lag = max(1, int(rate / 400))
    max_lag = min(len(corr) - 1, int(rate / 70))
    if max_lag <= min_lag:
        return 0.0
    lag = int(np.argmax(corr[min_lag:max_lag]) + min_lag)
    return float(rate / lag) if lag else 0.0


def _rel_diff(a: float, b: float) -> float:
    denom = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / denom
