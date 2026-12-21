# ruff: noqa: E501
"""FLUX style presets. The GPU image engine applies the matching suffix server-side."""

from __future__ import annotations

STYLE_PRESETS: dict[str, str] = {
    "flat_tech": "clean flat tech illustration, isometric, soft gradients, no text, high contrast, minimal",
    "cinematic": (
        "cinematic film still, shallow depth of field, volumetric light, anamorphic bokeh, "
        "dramatic color grade, 35mm grain, no text"
    ),
    "engraving": "antique steel engraving, cross-hatching, aged paper texture, museum archive plate, no text",
    "macro": "macro photography, extreme close-up, crisp detail, soft studio rim light, dark background, no text",
    "dusk_landscape": "wide dusk landscape, long shadows, purple and orange sky, atmospheric haze, epic scale, no text",
}
DEFAULT_PRESET = "cinematic"


def preset_suffix(name: str | None) -> str:
    return STYLE_PRESETS.get(name or DEFAULT_PRESET, STYLE_PRESETS[DEFAULT_PRESET])


def build_prompt(subject: str, preset: str | None = None) -> str:
    """Subject plus preset suffix, in the same form the GPU engine would build."""
    return f"{subject.strip().rstrip(',.')}, {preset_suffix(preset)}"
