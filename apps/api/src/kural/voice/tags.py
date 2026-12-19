"""Parse narration tags into TTS segments."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMOTIONS = ("neutral", "excited", "curious", "serious", "playful", "emphatic")
EMOTION_RE = re.compile(r"\[(" + "|".join(EMOTIONS) + r")\]", re.IGNORECASE)
PAUSE_RE = re.compile(r"\[pause\s+(\d+)\s*ms\]", re.IGNORECASE)
EMPH_RE = re.compile(r"\[emph\](.*?)\[/emph\]", re.IGNORECASE | re.DOTALL)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
TAG_RE = re.compile(
    r"\[(?:pause\s+\d+\s*ms|" + "|".join(EMOTIONS) + r"|/?emph)\]",
    re.IGNORECASE,
)


@dataclass
class Segment:
    text: str
    display: str
    emotion: str
    pause_ms: int = 0
    emphasis: bool = False
    exaggeration_boost: float = 0.0
    extras: dict[str, object] = field(default_factory=dict)


def strip_tags(text: str) -> str:
    cleaned = EMPH_RE.sub(r"\1", text)
    cleaned = PAUSE_RE.sub(" ", cleaned)
    cleaned = EMOTION_RE.sub(" ", cleaned)
    cleaned = TAG_RE.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def parse_tagged(text: str, default_emotion: str = "neutral") -> list[Segment]:
    emotion = default_emotion if default_emotion in EMOTIONS else "neutral"
    segments: list[Segment] = []
    cursor = 0
    tokens: list[tuple[str, str, int]] = []
    pattern = re.compile(
        r"\[(?:" + "|".join(EMOTIONS) + r")\]|\[pause\s+\d+\s*ms\]|\[emph\].*?\[/emph\]",
        re.IGNORECASE | re.DOTALL,
    )
    for match in pattern.finditer(text):
        if match.start() > cursor:
            tokens.append(("text", text[cursor : match.start()], 0))
        raw = match.group(0)
        pause = PAUSE_RE.fullmatch(raw)
        tagged_emotion = EMOTION_RE.fullmatch(raw)
        if pause:
            tokens.append(("pause", "", int(pause.group(1))))
        elif tagged_emotion:
            tokens.append(("emotion", tagged_emotion.group(1).lower(), 0))
        else:
            inner = EMPH_RE.fullmatch(raw)
            tokens.append(("emph", inner.group(1) if inner else raw, 0))
        cursor = match.end()
    if cursor < len(text):
        tokens.append(("text", text[cursor:], 0))

    pending_pause = 0
    for kind, value, pause_ms in tokens:
        if kind == "emotion":
            emotion = value
            continue
        if kind == "pause":
            pending_pause += pause_ms
            if segments:
                segments[-1].pause_ms += pause_ms
                pending_pause = 0
            continue
        chunk = value.strip()
        if not chunk:
            continue
        emphasis = kind == "emph"
        sentences = [part.strip() for part in SENTENCE_RE.split(chunk) if part.strip()]
        if not sentences:
            sentences = [chunk]
        for sentence in sentences:
            display = strip_tags(sentence)
            if not display:
                continue
            segments.append(
                Segment(
                    text=display,
                    display=display,
                    emotion=emotion,
                    pause_ms=pending_pause,
                    emphasis=emphasis,
                    exaggeration_boost=0.15 if emphasis else 0.0,
                )
            )
            pending_pause = 0
    if not segments and strip_tags(text):
        display = strip_tags(text)
        segments.append(Segment(text=display, display=display, emotion=emotion))
    return segments
