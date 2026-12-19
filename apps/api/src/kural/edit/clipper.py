"""Long-to-shorts clip finder."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage

from kural.config import get_settings
from kural.edit.build import split_sentences, words_from_transcript
from kural.edit.prompts import render_prompt
from kural.edit.schema import ClipCandidate, ClipsOut
from kural.llm.client import structured
from kural.llm.runtime import llm_pair

MIN_S = 15.0
MAX_S = 60.0


def _sentences(transcript: dict[str, Any]) -> list[dict[str, Any]]:
    return split_sentences(words_from_transcript(transcript))


def _snap(clip: ClipCandidate, sentences: list[dict[str, Any]]) -> ClipCandidate | None:
    if not sentences:
        return None
    start_s = min(sentences, key=lambda item: abs(float(item["start"]) - clip.start))
    end_s = min(sentences, key=lambda item: abs(float(item["end"]) - clip.end))
    start = float(start_s["start"])
    end = float(end_s["end"])
    if end <= start:
        return None
    duration = end - start
    if duration < MIN_S or duration > MAX_S:
        return None
    return ClipCandidate(
        start=round(start, 3),
        end=round(end, 3),
        title=clip.title or str(start_s["text"])[:60],
        hook=clip.hook or str(start_s["text"]),
        score=clip.score,
    )


def _drop_overlaps(clips: list[ClipCandidate]) -> list[ClipCandidate]:
    ordered = sorted(clips, key=lambda item: item.score, reverse=True)
    kept: list[ClipCandidate] = []
    for clip in ordered:
        if any(not (clip.end <= other.start or clip.start >= other.end) for other in kept):
            continue
        kept.append(clip)
    kept.sort(key=lambda item: item.start)
    return kept


def _heuristic(sentences: list[dict[str, Any]], n: int) -> list[ClipCandidate]:
    clips: list[ClipCandidate] = []
    for i, start_s in enumerate(sentences):
        end = float(start_s["end"])
        j = i
        while (
            j + 1 < len(sentences)
            and float(sentences[j + 1]["end"]) - float(start_s["start"]) <= MAX_S
        ):
            j += 1
            end = float(sentences[j]["end"])
            duration = end - float(start_s["start"])
            if duration >= MIN_S:
                hook = str(start_s["text"])
                score = min(1.0, 0.4 + 0.02 * len(hook.split()) + (0.2 if "?" in hook else 0.0))
                clips.append(
                    ClipCandidate(
                        start=round(float(start_s["start"]), 3),
                        end=round(end, 3),
                        title=hook[:72],
                        hook=hook,
                        score=round(score, 3),
                    )
                )
                break
    clips.sort(key=lambda item: item.score, reverse=True)
    return _drop_overlaps(clips)[:n]


def find_clips(transcript: dict[str, Any], n: int = 5) -> list[ClipCandidate]:
    sentences = _sentences(transcript)
    settings = get_settings()
    clips: list[ClipCandidate] = []
    if not settings.fake_llm:
        _chat, reasoner = llm_pair(settings)
        prompt = render_prompt("edit_clips.j2", sentences=sentences)
        try:
            parsed = structured(
                reasoner, ClipsOut, [HumanMessage(content=prompt)], node="edit_clips"
            )
            clips = list(parsed.clips)
        except Exception:
            clips = []
    if not clips:
        clips = _heuristic(sentences, n)
    snapped = [item for item in (_snap(clip, sentences) for clip in clips) if item is not None]
    return _drop_overlaps(snapped)[:n]
