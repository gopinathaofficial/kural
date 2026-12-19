"""Default Gopinath brand kit values used when no row exists yet."""

from __future__ import annotations

from typing import Any

DEFAULT_PILLARS: list[dict[str, str]] = [
    {"key": "frontend", "label": "Frontend", "accent": "#2E5BFF", "icon": "globe"},
    {"key": "backend", "label": "Backend", "accent": "#10B981", "icon": "server"},
    {"key": "system_design", "label": "System Design", "accent": "#8B5CF6", "icon": "layers"},
    {"key": "dsa", "label": "DSA", "accent": "#F59E0B", "icon": "code"},
    {"key": "ai_ml", "label": "AI/ML", "accent": "#EC4899", "icon": "cpu"},
    {"key": "infra", "label": "Infra/DevOps", "accent": "#0EA5E9", "icon": "cloud"},
    {"key": "databases", "label": "Databases", "accent": "#EF4444", "icon": "database"},
]

DEFAULT_COLORS: dict[str, str] = {
    "primary": "#2E5BFF",
    "accent2": "#10B981",
    "ink": "#111827",
    "bg": "#F6F7F9",
    "card": "#FFFFFF",
}

DEFAULT_FONTS: dict[str, str] = {
    "sans": "Inter",
    "display": "Space Grotesk",
    "mono": "JetBrains Mono",
}

DEFAULT_WATERMARK: dict[str, Any] = {"enabled": True, "position": "br", "opacity": 0.35}
DEFAULT_INTRO: dict[str, Any] = {"enabled": False, "duration_s": 0.8, "sting_path": None}
DEFAULT_OUTRO: dict[str, Any] = {"enabled": False, "duration_s": 1.2, "sting_path": None}

TEMPLATE_KINDS: tuple[tuple[str, str], ...] = (
    ("reel", "Reel"),
    ("carousel", "Carousel"),
    ("thumbnail", "Thumbnail"),
    ("story", "Story"),
)
