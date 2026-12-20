"""Enforce platform limits for each asset kind."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from kural.assets.schema import parse_asset_doc
from kural.reel.schema import require_valid_reel

_URL = re.compile(r"https?://\S+", re.IGNORECASE)
_HASHTAG = re.compile(r"(?<!\w)#\w+")
_EMOJI = re.compile(
    "[\U0001f300-\U0001faff\U00002700-\U000027bf\U0001f1e6-\U0001f1ff]+",
    flags=re.UNICODE,
)


class Violation(BaseModel):
    code: str
    message: str
    path: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


def x_weighted_length(text: str) -> int:
    """X counts every URL as 23 characters."""
    length = 0
    last = 0
    for match in _URL.finditer(text):
        length += match.start() - last
        length += 23
        last = match.end()
    length += len(text) - last
    return length


def hashtag_count(text: str) -> int:
    return len(_HASHTAG.findall(text))


def validate(kind: str, doc: dict[str, Any] | BaseModel) -> list[Violation]:
    payload = doc.model_dump() if isinstance(doc, BaseModel) else dict(doc)
    try:
        parsed = parse_asset_doc(kind, payload)
        data = parsed.model_dump()
    except Exception as exc:
        data = payload
        schema_error = [Violation(code="schema", message=str(exc))]
        extra = _dispatch(kind, data)
        return schema_error + extra
    return _dispatch(kind, data)


def _dispatch(kind: str, data: dict[str, Any]) -> list[Violation]:
    if kind == "reel":
        return _reel(data)
    if kind == "carousel":
        return _carousel(data, platform="instagram")
    if kind == "image_post":
        return _image_post(data)
    if kind == "thread":
        return _thread(data)
    if kind == "linkedin":
        return _linkedin(data)
    if kind == "linkedin_doc":
        return _linkedin_doc(data)
    if kind == "yt_long":
        return _yt_long(data)
    if kind == "blog":
        return _blog(data)
    if kind == "thumbnail":
        return _thumbnail(data)
    return [Violation(code="kind", message=f"unknown kind {kind}")]


def _reel(data: dict[str, Any]) -> list[Violation]:
    out: list[Violation] = []
    reel = data.get("reel") if isinstance(data.get("reel"), dict) else data
    scenes = reel.get("scenes") if isinstance(reel, dict) else None
    if not isinstance(scenes, list) or not scenes:
        out.append(Violation(code="reel.scenes", message="reel needs scenes"))
        return out
    try:
        require_valid_reel(reel)
    except ValueError as exc:
        out.append(Violation(code="reel.schema", message=str(exc)))
    seconds = 0.0
    for scene in scenes:
        if isinstance(scene, dict):
            raw = scene.get("duration") or scene.get("duration_s") or 0
            if isinstance(raw, (int, float)):
                seconds += float(raw)
    if seconds <= 0:
        seconds = 45.0
    if seconds > 180:
        out.append(Violation(code="shorts.duration", message="Shorts must be 180 s or shorter"))
    if seconds < 3 or seconds > 15 * 60:
        out.append(
            Violation(code="ig.reel.duration", message="Instagram reels must be 3 s to 15 min")
        )
    if seconds > 140:
        out.append(Violation(code="x.video.duration", message="X video must be 140 s or shorter"))
    captions_raw = data.get("captions")
    captions = captions_raw if isinstance(captions_raw, dict) else {}
    instagram_raw = captions.get("instagram")
    instagram = instagram_raw if isinstance(instagram_raw, dict) else {}
    caption = str(instagram.get("caption") or "")
    tags_raw = instagram.get("hashtags")
    tags = tags_raw if isinstance(tags_raw, list) else []
    if len(caption) > 2200:
        out.append(
            Violation(code="ig.caption", message="Instagram caption exceeds 2200 characters")
        )
    if len(tags) > 30 or hashtag_count(caption) > 30:
        out.append(Violation(code="ig.hashtags", message="Instagram allows at most 30 hashtags"))
    return out


def _need_alt(slides: list[Any], prefix: str) -> list[Violation]:
    out: list[Violation] = []
    for index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        alt = str(slide.get("alt") or "").strip()
        if not alt:
            out.append(
                Violation(
                    code="alt.missing",
                    message="every image needs alt text",
                    path=f"{prefix}[{index}].alt",
                )
            )
        elif len(alt) > 250:
            out.append(
                Violation(
                    code="alt.length",
                    message="alt text must be 250 characters or fewer",
                    path=f"{prefix}[{index}].alt",
                )
            )
    return out


def _ig_caption(caption: str, hashtags: list[Any]) -> list[Violation]:
    out: list[Violation] = []
    tags = [str(tag) for tag in hashtags]
    combined = caption + " " + " ".join(tags)
    if len(caption) > 2200:
        out.append(
            Violation(code="ig.caption", message="Instagram caption exceeds 2200 characters")
        )
    count = max(len(tags), hashtag_count(combined))
    if count > 30:
        out.append(Violation(code="ig.hashtags", message="Instagram allows at most 30 hashtags"))
    return out


def _carousel(data: dict[str, Any], *, platform: str) -> list[Violation]:
    slides_raw = data.get("slides")
    slides = slides_raw if isinstance(slides_raw, list) else []
    out: list[Violation] = []
    if platform == "instagram" and not (2 <= len(slides) <= 10):
        out.append(
            Violation(code="ig.carousel.slides", message="Instagram carousels need 2-10 slides")
        )
    out.extend(_need_alt(slides, "slides"))
    out.extend(_ig_caption(str(data.get("caption") or ""), list(data.get("hashtags") or [])))
    return out


def _image_post(data: dict[str, Any]) -> list[Violation]:
    slide = data.get("slide") if isinstance(data.get("slide"), dict) else {}
    out = _need_alt([slide], "slide")
    out.extend(_ig_caption(str(data.get("caption") or ""), list(data.get("hashtags") or [])))
    return out


def _thread(data: dict[str, Any]) -> list[Violation]:
    posts_raw = data.get("posts")
    posts = posts_raw if isinstance(posts_raw, list) else []
    out: list[Violation] = []
    tags = 0
    for index, post in enumerate(posts):
        text = str(post.get("text") or "") if isinstance(post, dict) else ""
        weighted = x_weighted_length(text)
        if weighted > 280:
            out.append(
                Violation(
                    code="x.length",
                    message="X posts must be 280 characters, with URLs counted as 23",
                    path=f"posts[{index}].text",
                    extra={"weighted": weighted},
                )
            )
        tags += hashtag_count(text)
    if tags > 2:
        out.append(Violation(code="x.hashtags", message="a thread may use at most 2 hashtags"))
    return out


def _linkedin(data: dict[str, Any]) -> list[Violation]:
    text = str(data.get("text") or "")
    out: list[Violation] = []
    if len(text) > 3000:
        out.append(
            Violation(
                code="li.length",
                message="LinkedIn posts must be 3000 characters or fewer",
            )
        )
    hook = str(data.get("hook_line") or "")
    if len(hook) > 150:
        out.append(
            Violation(code="li.hook", message="LinkedIn hook must be 150 characters or fewer")
        )
    if len(_EMOJI.findall(text)) > 2:
        out.append(Violation(code="li.emoji", message="LinkedIn posts allow at most 2 emoji"))
    return out


def _linkedin_doc(data: dict[str, Any]) -> list[Violation]:
    slides_raw = data.get("slides")
    slides = slides_raw if isinstance(slides_raw, list) else []
    out: list[Violation] = []
    if len(slides) > 300:
        out.append(
            Violation(code="li.doc.pages", message="LinkedIn documents allow at most 300 pages")
        )
    out.extend(_need_alt(slides, "slides"))
    return out


def _yt_long(data: dict[str, Any]) -> list[Violation]:
    out: list[Violation] = []
    title = str(data.get("title") or "")
    description = str(data.get("description") or "")
    tags = [str(tag) for tag in (data.get("tags") or [])]
    if len(title) > 100:
        out.append(
            Violation(code="yt.title", message="YouTube title must be 100 characters or fewer")
        )
    if len(description) > 5000:
        out.append(
            Violation(
                code="yt.description",
                message="YouTube description must be 5000 characters or fewer",
            )
        )
    if len("".join(tags)) > 500:
        out.append(
            Violation(code="yt.tags", message="YouTube tags must be 500 characters or fewer")
        )
    return out


def _blog(data: dict[str, Any]) -> list[Violation]:
    out: list[Violation] = []
    if not str(data.get("title") or "").strip():
        out.append(Violation(code="blog.title", message="blog title is required"))
    if not str(data.get("markdown") or "").strip():
        out.append(Violation(code="blog.markdown", message="blog markdown is required"))
    return out


def _thumbnail(data: dict[str, Any]) -> list[Violation]:
    out: list[Violation] = []
    variants_raw = data.get("variants")
    variants = variants_raw if isinstance(variants_raw, list) else []
    if len(variants) != 3:
        out.append(Violation(code="thumb.count", message="thumbnails need exactly 3 variants"))
    for index, variant in enumerate(variants):
        if not isinstance(variant, dict):
            continue
        words = str(variant.get("hook_text") or "").split()
        if len(words) > 5:
            out.append(
                Violation(
                    code="thumb.hook",
                    message="thumbnail hook text must be 5 words or fewer",
                    path=f"variants[{index}].hook_text",
                )
            )
    return out
