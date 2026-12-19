"""Build an EDL from a transcript: silence, fillers, retakes, punch-ins, overlays."""

from __future__ import annotations

import itertools
import re
import subprocess
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage

from kural.config import get_settings
from kural.edit.prompts import render_prompt
from kural.edit.schema import EditSettings, Edl, Overlay, OverlayPlan, RetakeOut, Segment, Word
from kural.llm.client import structured
from kural.llm.runtime import llm_pair

SILENCE_PAD_S = 0.12
GAP_MERGE_S = 0.08
FILLER_SINGLE = frozenset({"um", "uh", "erm", "uhm", "hmm"})
PUNCT_RE = re.compile(r"[^\w\s']+", re.UNICODE)
TOKEN_RE = re.compile(r"[a-z0-9']+")


def _norm(text: str) -> str:
    return PUNCT_RE.sub("", text).strip().lower()


def _tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower()))


def jaccard(a: str, b: str) -> float:
    left, right = _tokens(a), _tokens(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def words_from_transcript(transcript: dict[str, Any] | list[Any] | None) -> list[Word]:
    if transcript is None:
        return []
    raw_words: list[dict[str, Any]] = []
    if isinstance(transcript, list):
        raw_words = [item for item in transcript if isinstance(item, dict)]
    elif isinstance(transcript, dict):
        if isinstance(transcript.get("words"), list):
            raw_words = [item for item in transcript["words"] if isinstance(item, dict)]
        else:
            for segment in transcript.get("segments") or []:
                if not isinstance(segment, dict):
                    continue
                for item in segment.get("words") or []:
                    if isinstance(item, dict):
                        raw_words.append(item)
                if not segment.get("words") and segment.get("text"):
                    raw_words.append(
                        {
                            "w": str(segment.get("text")),
                            "start": float(segment.get("start") or 0),
                            "end": float(segment.get("end") or 0),
                        }
                    )
    words: list[Word] = []
    for item in raw_words:
        token = str(item.get("w") or item.get("word") or "").strip()
        if not token:
            continue
        words.append(
            Word(
                w=token,
                start=float(item.get("start") or 0.0),
                end=float(item.get("end") or 0.0),
                removed=bool(item.get("removed") or False),
                reason=item.get("reason"),
            )
        )
    words.sort(key=lambda word: (word.start, word.end))
    return words


def detect_silences(audio_path: Path | None) -> list[tuple[float, float]]:
    if audio_path is None or not audio_path.is_file():
        return []
    cmd = [
        "ffmpeg",
        "-i",
        str(audio_path),
        "-af",
        "silencedetect=noise=-35dB:d=0.45",
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return []
    text = proc.stderr or ""
    starts = [float(value) for value in re.findall(r"silence_start:\s*([0-9.]+)", text)]
    ends = [float(value) for value in re.findall(r"silence_end:\s*([0-9.]+)", text)]
    ranges: list[tuple[float, float]] = []
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else start
        if end > start:
            ranges.append((start, end))
    return ranges


def mark_silence(words: list[Word], silences: list[tuple[float, float]]) -> None:
    for word in words:
        if word.removed:
            continue
        for start, end in silences:
            if word.start >= start and word.end <= end:
                word.removed = True
                word.reason = "silence"
                break


def _pause_after(words: list[Word], index: int) -> float:
    if index + 1 >= len(words):
        return 1.0
    return max(0.0, words[index + 1].start - words[index].end)


def mark_fillers(words: list[Word]) -> None:
    i = 0
    while i < len(words):
        word = words[i]
        if word.removed:
            i += 1
            continue
        token = _norm(word.w)
        nxt = _norm(words[i + 1].w) if i + 1 < len(words) else ""
        sentence_initial = i == 0 or bool(re.search(r"[.!?]$", words[i - 1].w))
        if token in FILLER_SINGLE:
            word.removed = True
            word.reason = "filler"
        elif token == "you" and nxt == "know":
            word.removed = True
            word.reason = "filler"
            if i + 1 < len(words) and not words[i + 1].removed:
                words[i + 1].removed = True
                words[i + 1].reason = "filler"
            i += 2
            continue
        elif (
            token == "like" and (word.w.rstrip().endswith(",") or _pause_after(words, i) > 0.2)
        ) or (token == "basically" and sentence_initial):
            word.removed = True
            word.reason = "filler"
        i += 1


def split_sentences(words: list[Word]) -> list[dict[str, Any]]:
    sentences: list[dict[str, Any]] = []
    current: list[int] = []
    for index, word in enumerate(words):
        current.append(index)
        if re.search(r"[.!?]$", word.w) or index == len(words) - 1:
            kept = [words[i] for i in current]
            text = " ".join(item.w for item in kept)
            sentences.append(
                {
                    "index": len(sentences),
                    "text": text,
                    "start": kept[0].start,
                    "end": kept[-1].end,
                    "word_indexes": current[:],
                }
            )
            current = []
    return sentences


def _heuristic_retakes(sentences: list[dict[str, Any]]) -> tuple[set[int], set[int]]:
    drop: set[int] = set()
    emphasis: set[int] = set()
    for i in range(len(sentences) - 1):
        if jaccard(str(sentences[i]["text"]), str(sentences[i + 1]["text"])) >= 0.6:
            drop.add(i)
    kept_order = [s["index"] for s in sentences if s["index"] not in drop]
    for n, idx in enumerate(kept_order):
        if n % 3 == 0:
            emphasis.add(int(idx))
    return drop, emphasis


def _llm_retakes(sentences: list[dict[str, Any]]) -> tuple[set[int], set[int]]:
    settings = get_settings()
    if settings.fake_llm:
        return _heuristic_retakes(sentences)
    chat, _reasoner = llm_pair(settings)
    prompt = render_prompt("edit_retakes.j2", sentences=sentences)
    try:
        parsed = structured(chat, RetakeOut, [HumanMessage(content=prompt)], node="edit_retakes")
    except Exception:
        return _heuristic_retakes(sentences)
    drop: set[int] = set()
    for group in parsed.groups:
        if len(group) < 2:
            continue
        keep = max(group)
        for idx in group:
            if idx != keep:
                drop.add(int(idx))
    emphasis = {int(idx) for idx in parsed.emphasis}
    if not emphasis:
        _drop, emphasis = _heuristic_retakes(sentences)
        drop = drop or _drop
    return drop, emphasis


def mark_retakes(words: list[Word], sentences: list[dict[str, Any]]) -> set[int]:
    drop, emphasis = _llm_retakes(sentences)
    for sentence in sentences:
        if int(sentence["index"]) not in drop:
            continue
        for idx in sentence["word_indexes"]:
            if not words[idx].removed:
                words[idx].removed = True
                words[idx].reason = "retake"
    return emphasis


def build_segments(
    words: list[Word],
    *,
    silences: list[tuple[float, float]] | None = None,
    duration: float | None = None,
    punch_ins: bool = True,
    emphasis: set[int] | None = None,
    sentences: list[dict[str, Any]] | None = None,
) -> list[Segment]:
    kept = [word for word in words if not word.removed]
    if not kept:
        return []
    ranges: list[list[float]] = []
    start = kept[0].start
    end = kept[0].end
    for word in kept[1:]:
        gap = word.start - end
        if gap < GAP_MERGE_S:
            end = max(end, word.end)
            continue
        ranges.append([start, end])
        start = word.start
        end = word.end
    ranges.append([start, end])

    silence_cuts = silences or []
    split: list[list[float]] = []
    for src_in, src_out in ranges:
        pieces = [[src_in, src_out]]
        for silence_start, silence_end in silence_cuts:
            inner_start = silence_start + SILENCE_PAD_S
            inner_end = silence_end - SILENCE_PAD_S
            if inner_end - inner_start < 0.02:
                continue
            next_pieces: list[list[float]] = []
            for piece_in, piece_out in pieces:
                if inner_end <= piece_in or inner_start >= piece_out:
                    next_pieces.append([piece_in, piece_out])
                    continue
                if piece_in < inner_start:
                    next_pieces.append([piece_in, min(piece_out, silence_start + SILENCE_PAD_S)])
                if piece_out > inner_end:
                    next_pieces.append([max(piece_in, silence_end - SILENCE_PAD_S), piece_out])
            pieces = [item for item in next_pieces if item[1] - item[0] > 0.02]
        split.extend(pieces)

    if duration is not None:
        for item in split:
            item[0] = max(0.0, item[0])
            item[1] = min(duration, item[1])

    merged: list[list[float]] = []
    for src_in, src_out in split:
        if merged and src_in - merged[-1][1] < GAP_MERGE_S:
            merged[-1][1] = max(merged[-1][1], src_out)
        else:
            merged.append([src_in, src_out])

    emphasis_times: list[float] = []
    if punch_ins and sentences:
        marks = emphasis or set()
        for sentence in sentences:
            if int(sentence["index"]) in marks:
                emphasis_times.append(float(sentence["start"]))

    segments: list[Segment] = []
    for src_in, src_out in merged:
        zoom = 1.0
        if punch_ins and any(src_in - 0.05 <= t <= src_out + 0.05 for t in emphasis_times):
            zoom = 1.15
        segments.append(Segment(src_in=round(src_in, 3), src_out=round(src_out, 3), zoom=zoom))
    return segments


def _heuristic_overlays(sentences: list[dict[str, Any]], duration: float) -> list[Overlay]:
    overlays = [
        Overlay(
            kind="lower_third",
            start=1.0,
            end=min(4.0, max(1.2, duration)),
            text="Gopinath · @gopinath",
        )
    ]
    if sentences:
        takeaway = sentences[-1]
        overlays.append(
            Overlay(
                kind="pattern",
                start=max(0.0, duration - 4.0),
                end=duration,
                scene={
                    "id": "overlay-takeaway",
                    "type": "keypoint",
                    "narration": str(takeaway["text"]),
                    "term": "Takeaway",
                    "definition": str(takeaway["text"])[:80],
                    "accent": "blue",
                },
            )
        )
    return overlays[:4]


def plan_overlays(
    sentences: list[dict[str, Any]],
    duration: float,
    catalog: list[dict[str, Any]] | None = None,
) -> list[Overlay]:
    settings = get_settings()
    if settings.fake_llm:
        return _heuristic_overlays(sentences, duration)
    chat, _reasoner = llm_pair(settings)
    prompt = render_prompt(
        "edit_overlays.j2",
        sentences=sentences,
        catalog=catalog or [],
        duration=duration,
        brand_name=settings.brand,
        brand_handle=settings.handle,
    )
    try:
        parsed = structured(chat, OverlayPlan, [HumanMessage(content=prompt)], node="edit_overlays")
        overlays = list(parsed.overlays)[:5]
        if not any(item.kind == "lower_third" for item in overlays):
            overlays.insert(
                0,
                Overlay(
                    kind="lower_third",
                    start=1.0,
                    end=4.0,
                    text=f"{settings.brand} · {settings.handle}",
                ),
            )
        return overlays
    except Exception:
        return _heuristic_overlays(sentences, duration)


def _restrict_range(words: list[Word], start: float | None, end: float | None) -> list[Word]:
    if start is None and end is None:
        return words
    lo = 0.0 if start is None else start
    hi = 1e9 if end is None else end
    out: list[Word] = []
    for word in words:
        clone = word.model_copy()
        if clone.end < lo or clone.start > hi:
            clone.removed = True
            clone.reason = clone.reason or "user"
        out.append(clone)
    return out


def build_edl(
    media: dict[str, Any],
    settings: EditSettings | dict[str, Any] | None = None,
    *,
    audio_path: Path | None = None,
    catalog: list[dict[str, Any]] | None = None,
) -> Edl:
    cfg = (
        settings
        if isinstance(settings, EditSettings)
        else EditSettings.model_validate(settings or {})
    )
    transcript = media.get("transcript") if isinstance(media.get("transcript"), dict) else media
    source = transcript if isinstance(transcript, dict) else media.get("transcript")
    words = words_from_transcript(source)
    if not words and isinstance(media.get("words"), list):
        words = words_from_transcript({"words": media["words"]})
    words = _restrict_range(words, cfg.range_start, cfg.range_end)
    audio = audio_path
    if audio is None:
        raw = media.get("audio_path") or media.get("audio")
        audio = Path(str(raw)) if raw else None
    silences = detect_silences(audio)
    if not silences:
        # Fall back to transcript gaps longer than 0.45 s when ffmpeg is unavailable.
        for prev, nxt in itertools.pairwise(words):
            gap = nxt.start - prev.end
            if gap >= 0.45:
                silences.append((prev.end, nxt.start))
    mark_silence(words, silences)
    mark_fillers(words)
    sentences = split_sentences(words)
    emphasis = mark_retakes(words, sentences)
    duration = float(media.get("duration_s") or (words[-1].end if words else 0.0))
    segments = build_segments(
        words,
        silences=silences,
        duration=duration or None,
        punch_ins=cfg.punch_ins,
        emphasis=emphasis,
        sentences=split_sentences(words),
    )
    from kural.edit.timeline import output_duration

    edl = Edl(
        media_id=str(media.get("id") or media.get("media_id") or ""),
        output=cfg.output,
        words=words,
        segments=segments,
        captions=cfg.captions,
        caption_style=cfg.caption_style,
        intro=cfg.intro,
        outro=cfg.outro,
        music=cfg.music,
        punch_ins=cfg.punch_ins,
    )
    overlays = plan_overlays(sentences, output_duration(edl), catalog=catalog)
    if segments and overlays:
        segments[0].overlays = overlays
        edl.segments = segments
    return edl
