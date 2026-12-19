"""EDL builder removes fixture silences, fillers, and the earlier retake."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kural.config import get_settings
from kural.edit.build import build_edl
from kural.edit.schema import EditSettings
from kural.edit.timeline import output_duration

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "footage"


@pytest.fixture(autouse=True)
def _fake_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _groups(words: list) -> list[list]:
    groups: list[list] = []
    current: list = []
    for word in words:
        current.append(word)
        if str(word.w).endswith((".", "?", "!")):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def test_build_edl_cuts_silence_fillers_and_retake() -> None:
    transcript = json.loads((FIXTURE / "transcript.json").read_text(encoding="utf-8"))
    truth = json.loads((FIXTURE / "ground_truth.json").read_text(encoding="utf-8"))
    media = {
        "id": "fixture-media",
        "transcript": transcript,
        "duration_s": truth["source_duration_s"],
        "audio_path": str(FIXTURE / "audio.wav"),
    }
    edl = build_edl(media, EditSettings(), audio_path=FIXTURE / "audio.wav")

    silences = [item for item in truth["silences"] if float(item["duration"]) >= 0.45]
    reduced = 0
    for silence in silences:
        start, end = float(silence["start"]), float(silence["end"])
        covered = 0.0
        for segment in edl.segments:
            lo = max(segment.src_in, start)
            hi = min(segment.src_out, end)
            if hi > lo:
                covered += hi - lo
        if covered <= 0.24 + 1e-3:
            reduced += 1
    assert reduced / max(len(silences), 1) >= 0.9

    fillers = [word for word in edl.words if word.w.lower().strip(".,") in {"um", "uh"}]
    assert fillers
    assert all(word.removed and word.reason == "filler" for word in fillers)

    groups = _groups(edl.words)
    retake = next(
        group
        for group in groups
        if "the buckets." in " ".join(word.w.lower() for word in group)
        and "many" not in " ".join(word.w.lower() for word in group)
    )
    kept = next(group for group in groups if "many buckets" in " ".join(w.w.lower() for w in group))
    assert all(word.removed and word.reason == "retake" for word in retake)
    assert all(not word.removed for word in kept)

    expected = float(truth["expected_duration_s"])
    actual = output_duration(edl)
    assert abs(actual - expected) / expected <= 0.05
