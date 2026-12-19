"""Whole-word TTS lexicon. Captions keep the original spelling."""

from __future__ import annotations

import re
from typing import Any

DEFAULT_LEXICON: dict[str, str] = {
    "k8s": "kubernetes",
    "SQL": "sequel",
    "CLI": "C L I",
    "JSON": "jason",
    "nginx": "engine x",
    "Kural": "koo-ral",
    "Gopinath": "go-pee-nath",
    "async": "a-sink",
    "OAuth": "oh auth",
    "LLM": "L L M",
}


def _pairs(lexicon: Any) -> dict[str, str]:
    merged = {key.lower(): value for key, value in DEFAULT_LEXICON.items()}
    if isinstance(lexicon, dict):
        for key, value in lexicon.items():
            merged[str(key).lower()] = str(value)
        return merged
    if isinstance(lexicon, list):
        for item in lexicon:
            if isinstance(item, dict):
                term = item.get("term") or item.get("from") or item.get("src")
                spoken = item.get("spoken") or item.get("to") or item.get("dst")
                if term and spoken:
                    merged[str(term).lower()] = str(spoken)
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                merged[str(item[0]).lower()] = str(item[1])
    return merged


def apply_lexicon(text: str, lexicon: Any = None) -> str:
    mapping = _pairs(lexicon)
    if not mapping:
        return text

    def replace(match: re.Match[str]) -> str:
        word = match.group(0)
        spoken = mapping.get(word.lower())
        return spoken if spoken is not None else word

    terms = sorted(mapping, key=len, reverse=True)
    pattern = r"\b(?:" + "|".join(re.escape(term) for term in terms) + r")\b"
    return re.sub(pattern, replace, text, flags=re.IGNORECASE)
