# ruff: noqa: E501
"""Pixel and manifest QA for cinematic shots: blank frames, caption contrast, safe area, licenses."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from kural.visuals.assets.cache import AssetCache
from kural.visuals.assets.commons import needs_attribution

MIN_STDDEV = 4.0
MIN_CAPTION_CONTRAST = 4.5
CAPTION_BAND = (0.70, 0.90)  # fraction of frame height where captions sit
SIDE_MARGIN = 0.04
MARGIN_ACTIVITY_MAX = 0.02


def _luma(img: Image.Image) -> np.ndarray:
    rgb = np.asarray(img.convert("RGB"), dtype=np.float64) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return np.asarray(0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2])


def is_blank(img: Image.Image) -> bool:
    gray = np.asarray(img.convert("L"), dtype=np.float64)
    return bool(gray.std() < MIN_STDDEV)


def caption_contrast(img: Image.Image) -> float:
    """WCAG contrast between caption text (bright tail) and the backdrop behind it."""
    lum = _luma(img)
    h = lum.shape[0]
    band = lum[int(h * CAPTION_BAND[0]) : int(h * CAPTION_BAND[1])]
    text = float(np.percentile(band, 99.5))
    back = float(np.median(band))
    hi, lo = max(text, back), min(text, back)
    return (hi + 0.05) / (lo + 0.05)


def margin_activity(img: Image.Image) -> float:
    """Share of strong horizontal edges in the side margins. High values mean content hits the edge."""
    gray = np.asarray(img.convert("L"), dtype=np.float64)
    edges = np.abs(np.diff(gray, axis=1))
    w = edges.shape[1]
    m = max(1, int(w * SIDE_MARGIN))
    return float(max((edges[:, :m] > 90).mean(), (edges[:, -m:] > 90).mean()))


def check_still(path: Path, *, expect_caption: bool = True) -> list[str]:
    img = Image.open(path)
    problems: list[str] = []
    if is_blank(img):
        problems.append("blank frame")
    if expect_caption:
        ratio = caption_contrast(img)
        # A caption-free band (no bright text) legitimately has ratio near 1; only flag when text-like
        # pixels exist but are too close to the background.
        text_like = float(np.percentile(_luma(img)[int(img.height * CAPTION_BAND[0]) : int(img.height * CAPTION_BAND[1])], 99.5))
        if text_like > 0.2 and ratio < MIN_CAPTION_CONTRAST:
            problems.append(f"caption contrast {ratio:.1f}:1")
    if margin_activity(img) > MARGIN_ACTIVITY_MAX:
        problems.append("content touches the side margins")
    return problems


def check_stills(paths: list[Path]) -> dict[str, Any]:
    failures = {p.name: issues for p in paths if (issues := check_still(p))}
    return {
        "name": "visual_stills",
        "passed": not failures,
        "detail": "ok" if not failures else "; ".join(f"{k}: {', '.join(v)}" for k, v in failures.items()),
    }


def license_report(reel: dict[str, Any], data_dir: Path) -> dict[str, Any]:
    """Every file-backed backdrop must have a manifest entry with a license, and credits where required."""
    cache = AssetCache(Path(data_dir) / "assets")
    manifest = cache._load()
    by_file = {str(v.get("file")): k for k, v in manifest.items() if isinstance(v, dict)}
    problems: list[str] = []
    for scene in reel.get("scenes", []):
        backdrop = ((scene.get("visual") or {}).get("backdrop")) or {}
        src = backdrop.get("src")
        if not src:
            continue
        name = Path(str(src)).name
        key = by_file.get(name)
        if key is None:
            problems.append(f"{scene.get('id')}: {name} is not in the asset manifest")
            continue
        entry = manifest[key]
        if not entry.get("license"):
            problems.append(f"{scene.get('id')}: {name} has no license")
        elif needs_attribution(str(entry["license"])) and not entry.get("credit"):
            problems.append(f"{scene.get('id')}: {name} needs attribution")
    return {
        "name": "asset_licenses",
        "passed": not problems,
        "detail": "ok" if not problems else "; ".join(problems),
    }
