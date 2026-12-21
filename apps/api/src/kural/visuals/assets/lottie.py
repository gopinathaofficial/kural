"""Bundled MIT-licensed Lottie icons (useAnimations). The director may only pick ids from this catalog."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_CATALOG = Path(__file__).with_name("lottie_catalog.json")


@lru_cache(maxsize=1)
def catalog() -> dict[str, list[str]]:
    data = json.loads(_CATALOG.read_text())
    return {i["id"]: list(i["keywords"]) for i in data["icons"]}


def icon_ids() -> list[str]:
    return sorted(catalog())


# Spoken concept -> icon. Order matters: earlier entries win.
CONCEPTS: list[tuple[tuple[str, ...], str]] = [
    (("loss", "error", "drops", "decrease", "descent", "downhill", "minimum"), "trending-down"),
    (("knobs", "parameters", "weights", "settings", "tune", "tuning", "hyperparameters"), "settings"),
    (("gpu", "chip", "compute", "processor", "hardware", "model", "models"), "cpu"),
    (("data", "dataset", "database", "memory", "storage"), "database"),
    (("billion", "billions", "million", "millions", "scale", "bigger", "growth"), "bar-chart-2"),
    (("fast", "speed", "step", "steps", "instantly", "power", "energy"), "zap"),
    (("goal", "target", "aim", "best", "lowest", "optimal"), "target"),
    (("layer", "layers", "stack", "depth"), "layers"),
    (("network", "branch", "paths", "backpropagation", "backward", "backwards"), "git-branch"),
    (("time", "year", "years", "history", "later", "clock"), "clock"),
    (("search", "find", "finding", "explore", "discover"), "explore"),
    (("secure", "security", "private", "privacy", "lock"), "lock"),
    (("cloud", "server", "servers", "internet"), "cloud"),
    (("code", "program", "algorithm", "function", "line"), "code"),
    (("idea", "insight", "realize", "key"), "key"),
    (("repeat", "again", "loop", "iterate", "cycle"), "repeat"),
    (("slope", "improve", "better", "increase", "rise", "accuracy"), "trending-up"),
    (("world", "global", "everyone"), "globe"),
]


def pick_icon(text: str) -> tuple[str, str] | None:
    """(icon, spoken word) for the first concept found in the narration, else None."""
    for raw in text.split():
        word = "".join(ch for ch in raw if ch.isalnum()).lower()
        for words, icon in CONCEPTS:
            if word in words and icon in catalog():
                return icon, word
    return None


__all__ = ["CONCEPTS", "catalog", "icon_ids", "pick_icon"]
