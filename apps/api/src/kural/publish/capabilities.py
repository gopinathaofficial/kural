"""Shared platform capability registry for calendar and publishing."""

from __future__ import annotations

from typing import Any

CAPABILITIES: dict[str, dict[str, Any]] = {
    "instagram": {
        "formats": {
            "reel": {"media": ["video"], "ordered": False},
            "carousel": {"media": ["image"], "ordered": True, "min": 2, "max": 10},
            "image": {"media": ["image"], "ordered": False},
        }
    },
    "youtube": {
        "formats": {
            "video": {"media": ["video"], "optional": ["thumbnail"]},
        }
    },
    "x": {
        "formats": {
            "thread": {"media": [], "ordered_posts": True},
        }
    },
    "linkedin": {
        "formats": {
            "text": {"media": []},
            "document": {"media": ["pdf", "image"], "ordered": True},
        }
    },
}

KIND_TO_FORMAT = {
    "reel": ("instagram", "reel"),
    "carousel": ("instagram", "carousel"),
    "image_post": ("instagram", "image"),
    "thread": ("x", "thread"),
    "linkedin": ("linkedin", "text"),
    "linkedin_doc": ("linkedin", "document"),
    "yt_long": ("youtube", "video"),
}


def validate_delivery(
    kind: str, platform: str, fmt: str, files: list[dict[str, Any]], doc: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    expected = KIND_TO_FORMAT.get(kind)
    carousel_ok = kind == "carousel" and platform == "instagram" and fmt == "carousel"
    if expected and (platform, fmt) != expected and not carousel_ok and expected[0] != platform:
        errors.append(f"{kind} cannot be delivered as {platform} {fmt}.")
    spec = (CAPABILITIES.get(platform) or {}).get("formats", {}).get(fmt)
    if spec is None:
        errors.append(f"{platform} does not support {fmt}.")
        return errors
    roles = [str(item.get("role") or item.get("kind") or "") for item in files]
    names = [str(item.get("path") or "") for item in files]
    media_names = [name for name in names if not name.endswith(".zip")]
    if any(name.endswith(".zip") for name in names) and not media_names:
        errors.append("ZIP archives are not publishable media.")
    if kind in {"blog", "thumbnail"} and fmt == "video":
        errors.append("A blog or thumbnail is not a publishable video.")
    if fmt == "carousel":
        images = [item for item in files if str(item.get("path") or "").endswith(".png")]
        if len(images) < 2:
            errors.append("Instagram carousels need ordered images.")
    if fmt == "reel" and not any(str(item.get("path") or "").endswith(".mp4") for item in files):
        errors.append("Instagram reels need a video file.")
    if fmt == "video" and not any(str(item.get("path") or "").endswith(".mp4") for item in files):
        errors.append("YouTube deliveries need a video file.")
    if fmt == "thread":
        posts_raw = doc.get("posts")
        posts = posts_raw if isinstance(posts_raw, list) else []
        if len(posts) < 1:
            errors.append("X threads need ordered posts.")
    if fmt == "document" and not any(
        str(item.get("path") or "").endswith((".pdf", ".png")) for item in files
    ):
        errors.append("LinkedIn documents need a PDF or ordered images.")
    del roles
    return errors
