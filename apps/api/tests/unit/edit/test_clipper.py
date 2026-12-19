"""FakeLLM/heuristic clipper returns bounded, non-overlapping sentence clips."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from kural.config import get_settings
from kural.edit.build import split_sentences, words_from_transcript
from kural.edit.clipper import find_clips

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "footage"


@pytest.fixture(autouse=True)
def _fake_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_find_clips_returns_three_bounded_candidates() -> None:
    transcript = json.loads((FIXTURE / "transcript.json").read_text(encoding="utf-8"))
    clips = find_clips(transcript, n=5)
    assert len(clips) >= 3
    sentences = split_sentences(words_from_transcript(transcript))
    starts = {round(float(item["start"]), 3) for item in sentences}
    ends = {round(float(item["end"]), 3) for item in sentences}
    for clip in clips:
        duration = clip.end - clip.start
        assert 15.0 <= duration <= 60.0
        assert round(clip.start, 3) in starts
        assert round(clip.end, 3) in ends
    ordered = sorted(clips, key=lambda item: item.start)
    for prev, nxt in itertools.pairwise(ordered):
        assert nxt.start >= prev.end - 1e-6
