"""Guided enrollment prompts: 6 emotions x 3 sentences, about 12-18 words."""

from __future__ import annotations

PROMPTS: dict[str, list[str]] = {
    "neutral": [
        "A hash map stores keys and values, and finds them in constant time on average.",
        "A binary search halves the remaining range on every comparison it makes.",
        "Indexes speed up reads, but every extra index makes writes a little slower.",
    ],
    "excited": [
        "This one trick made my API ten times faster, and you can use it today!",
        "We just shipped the cache layer, and the latency graph finally looks sane!",
        "Look at this flame graph: the hot path dropped from eighty milliseconds to nine!",
    ],
    "curious": [
        "Have you ever wondered what actually happens when you type a URL and press enter?",
        "Why does this query get slower after the table grows past a million rows?",
        "What if the bug is not in your code, but in the default timeout nobody checked?",
    ],
    "serious": [
        "If you skip input validation here, you are opening the door to a real security incident.",
        "A missing timeout can pin every worker until the whole service stops answering.",
        "Never log raw tokens: one leaked line is enough to take over the account.",
    ],
    "playful": [
        "Spoiler: the bug was a missing semicolon. It is always the semicolon.",
        "The cache was fine. The cache key was my birthday. That one is on me.",
        "I named the variable temp. Then I named the next one temp2. We need to talk.",
    ],
    "emphatic": [
        "Do not, and I mean do not, store passwords in plain text. Ever.",
        "This is the part that matters: measure first, then change one thing.",
        "Stop retrying forever. Back off, cap the attempts, and surface the error.",
    ],
}


def guided_prompts() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for emotion, sentences in PROMPTS.items():
        for index, text in enumerate(sentences):
            rows.append({"emotion": emotion, "index": str(index), "text": text})
    return rows
