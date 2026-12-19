"""Caption helpers for publishers."""

from __future__ import annotations

from typing import Any


def youtube_snippet(captions: dict[str, Any], fallback_title: str) -> dict[str, Any]:
    youtube = captions.get("youtube") if isinstance(captions.get("youtube"), dict) else captions
    title = str((youtube or {}).get("title") or fallback_title)
    if "#shorts" not in title.lower():
        title = f"{title} #shorts"
    description = str((youtube or {}).get("description") or "")
    return {"title": title[:100], "description": description}


def instagram_caption(captions: dict[str, Any]) -> str:
    instagram = (
        captions.get("instagram") if isinstance(captions.get("instagram"), dict) else captions
    )
    caption = str((instagram or {}).get("caption") or "")
    tags = (instagram or {}).get("hashtags") or []
    if isinstance(tags, list) and tags:
        caption = (caption + "\n\n" + " ".join(str(tag) for tag in tags)).strip()
    return caption[:2200]
