"""Build SRT captions from word timings."""

from __future__ import annotations

from typing import Any


def _ts(seconds: float) -> str:
    total_ms = max(0, round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _word_text(word: dict[str, Any]) -> str:
    return str(word.get("word") or word.get("text") or "").strip()


def _word_start(word: dict[str, Any]) -> float:
    for key in ("start", "start_s", "t0"):
        if key in word:
            return float(word[key])
    return 0.0


def _word_end(word: dict[str, Any]) -> float:
    for key in ("end", "end_s", "t1"):
        if key in word:
            return float(word[key])
    return _word_start(word) + 0.4


def to_srt(words: list[dict[str, Any]], max_chars: int = 42, max_lines: int = 2) -> str:
    """Group words into cues of at most ``max_lines`` lines of ``max_chars``."""
    cues: list[tuple[float, float, list[str]]] = []
    lines: list[str] = []
    current = ""
    cue_start: float | None = None
    cue_end = 0.0

    def flush_line() -> None:
        nonlocal current
        if current:
            lines.append(current)
            current = ""

    def flush_cue() -> None:
        nonlocal lines, cue_start
        flush_line()
        if lines and cue_start is not None:
            cues.append((cue_start, cue_end, list(lines)))
        lines = []
        cue_start = None

    for word in words:
        text = _word_text(word)
        if not text:
            continue
        start = _word_start(word)
        end = _word_end(word)
        if cue_start is None:
            cue_start = start
        candidate = f"{current} {text}".strip()
        if current and len(candidate) > max_chars:
            flush_line()
            if len(lines) >= max_lines:
                flush_cue()
                cue_start = start
            current = text
        else:
            current = candidate
        cue_end = end
    flush_cue()

    blocks: list[str] = []
    for index, (start, end, cue_lines) in enumerate(cues, start=1):
        body = "\n".join(cue_lines)
        blocks.append(f"{index}\n{_ts(start)} --> {_ts(end)}\n{body}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def words_from_timeline(timeline: dict[str, Any] | list[Any] | None) -> list[dict[str, Any]]:
    if timeline is None:
        return []
    if isinstance(timeline, list):
        return [item for item in timeline if isinstance(item, dict)]
    for key in ("words", "word_timings", "captions"):
        value = timeline.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    scenes = timeline.get("scenes")
    collected: list[dict[str, Any]] = []
    if isinstance(scenes, list):
        for scene in scenes:
            if isinstance(scene, dict) and isinstance(scene.get("words"), list):
                collected.extend(item for item in scene["words"] if isinstance(item, dict))
    return collected
