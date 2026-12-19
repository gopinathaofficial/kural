from __future__ import annotations

import json
from pathlib import Path

import pytest

from kural.voice.synth import synthesize_reel

REEL = {
    "meta": {
        "slug": "voice-fixture",
        "brand": "Gopinath",
        "handle": "@gopinath",
        "category": "backend",
        "title": "Voice",
        "hashtags": ["#voice"],
    },
    "scenes": [
        {"id": "hook", "type": "title", "narration": "This cache is fast.", "emotion": "excited"},
        {"id": "body", "type": "keypoint", "narration": "Hash maps stay constant time."},
        {"id": "cta", "type": "cta", "narration": "Follow for more simple explanations."},
    ],
}


@pytest.mark.asyncio
async def test_synthesize_reel_writes_wavs_and_timings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from kural.config import get_settings

    get_settings.cache_clear()
    job_dir = tmp_path / "jobs" / "abc"
    profile = {
        "id": "p1",
        "engine": "chatterbox",
        "default_emotion": "neutral",
        "emotion_params": {},
        "lexicon": [],
    }
    samples = [{"path": "voices/p1/neutral/a.wav", "emotion": "neutral", "qa": {"score": 0.9}}]
    result = await synthesize_reel(profile, REEL, job_dir, samples=samples)
    assert result.audio_mode == "prebuilt"
    for scene_id in ("hook", "body", "cta"):
        assert (job_dir / "audio" / f"{scene_id}.wav").is_file()
    timings = json.loads((job_dir / "word-timings.json").read_text(encoding="utf-8"))
    assert set(timings) >= {"hook", "body", "cta"}
    for words in timings.values():
        assert isinstance(words, list)
        for item in words:
            assert {"word", "start", "end"} <= set(item)
    get_settings.cache_clear()
