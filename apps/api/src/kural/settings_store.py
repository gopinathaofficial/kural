"""Persisted studio defaults (brand, handle, voice) under DATA_DIR."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kural.config import Settings, get_settings


def store_path(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    return Path(cfg.data_dir) / "kural-settings.json"


def load_overrides(settings: Settings | None = None) -> dict[str, Any]:
    path = store_path(settings)
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def save_overrides(values: dict[str, Any], settings: Settings | None = None) -> dict[str, Any]:
    cfg = settings or get_settings()
    current = load_overrides(cfg)
    for key in ("brand", "handle", "voice"):
        if key in values and values[key] is not None:
            current[key] = str(values[key])
    path = store_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    return current


def resolved_branding(settings: Settings | None = None) -> dict[str, str]:
    cfg = settings or get_settings()
    overrides = load_overrides(cfg)
    return {
        "brand": str(overrides.get("brand") or cfg.brand),
        "handle": str(overrides.get("handle") or cfg.handle),
        "voice": str(overrides.get("voice") or cfg.voice),
    }
