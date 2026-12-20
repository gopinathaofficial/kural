"""Rewrite one scene, slide, hook, or post without touching the rest of the draft."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from typing import Any

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ConfigDict, Field

from kural.assets.schema import parse_asset_doc
from kural.config import get_settings
from kural.llm.client import structured
from kural.llm.runtime import llm_pair

_QUOTE = re.compile(r"[\"“](.+?)[\"”]")


class _Loose(BaseModel):
    model_config = ConfigDict(extra="allow")


class _SceneOut(_Loose):
    narration: str | None = None
    headline: str | None = None
    caption: str | None = None


class _SlideOut(_Loose):
    title: str | None = Field(default=None, max_length=70)
    body: str | None = None
    alt: str | None = None


class _TextOut(_Loose):
    text: str | None = None
    hook_line: str | None = None
    title: str | None = None
    markdown: str | None = None
    narration: str | None = None
    hook_text: str | None = None


def scopes_for(kind: str, doc: dict[str, Any]) -> list[dict[str, Any]]:
    payload = _unwrap(kind, doc)
    if kind == "reel":
        scenes = _list(payload.get("scenes"))
        return [
            {
                "part": index,
                "label": "Hook" if index == 0 else f"Scene {index + 1}",
                "id": str(scene.get("id") or index),
            }
            for index, scene in enumerate(scenes)
        ]
    if kind in {"carousel", "linkedin_doc"}:
        slides = _list(payload.get("slides"))
        return [
            {
                "part": index,
                "label": "Hook" if index == 0 else f"Slide {index + 1}",
                "id": str(index),
            }
            for index, _slide in enumerate(slides)
        ]
    if kind == "image_post":
        return [{"part": 0, "label": "Hook", "id": "slide"}]
    if kind == "thread":
        posts = _list(payload.get("posts"))
        return [
            {
                "part": index,
                "label": "Hook" if index == 0 else f"Post {index + 1}",
                "id": str(index),
            }
            for index, _post in enumerate(posts)
        ]
    if kind == "linkedin":
        return [
            {"part": 0, "label": "Hook", "id": "hook"},
            {"part": 1, "label": "Body", "id": "body"},
        ]
    if kind == "blog":
        return [
            {"part": 0, "label": "Hook", "id": "title"},
            {"part": 1, "label": "Body", "id": "markdown"},
        ]
    if kind == "yt_long":
        script = _list(payload.get("script"))
        rows = [{"part": 0, "label": "Hook", "id": "title"}]
        rows.extend(
            {"part": index + 1, "label": f"Section {index + 1}", "id": str(index)}
            for index, _section in enumerate(script)
        )
        return rows
    if kind == "thumbnail":
        variants = _list(payload.get("variants"))
        return [
            {"part": index, "label": f"Hook {index + 1}", "id": str(index)}
            for index, _variant in enumerate(variants)
        ]
    return [{"part": 0, "label": "Hook", "id": "0"}]


def apply_scoped_regenerate(
    kind: str,
    doc: dict[str, Any],
    instruction: str,
    part: int | None,
) -> dict[str, Any]:
    text = (instruction or "").strip()
    if not text:
        raise ValueError("An instruction is required.")
    payload = deepcopy(doc if isinstance(doc, dict) else {})
    index = 0 if part is None else int(part)
    scopes = scopes_for(kind, payload)
    if index < 0 or index >= len(scopes):
        raise ValueError("That scene, slide, or hook is not on this draft.")
    if get_settings().fake_llm:
        _apply_fake(kind, payload, text, index)
    else:
        _apply_model(kind, payload, text, index)
    parsed = parse_asset_doc(kind, payload)
    return parsed.model_dump()


def _unwrap(kind: str, doc: dict[str, Any]) -> dict[str, Any]:
    if kind == "reel" and isinstance(doc.get("reel"), dict):
        return dict(doc["reel"])
    return dict(doc)


def _list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [dict(item) for item in value if isinstance(item, dict)]


def _honor(original: str, instruction: str, limit: int | None = None) -> str:
    match = _QUOTE.search(instruction)
    text = match.group(1).strip() if match else instruction.strip()
    if not text:
        text = original
    if limit is not None:
        text = text[:limit]
    if not text:
        raise ValueError("Instruction produced empty text.")
    return text


def _apply_fake(kind: str, doc: dict[str, Any], instruction: str, part: int) -> None:
    if kind == "reel":
        reel = dict(doc.get("reel") or doc)
        scenes = _list(reel.get("scenes"))
        scene = dict(scenes[part])
        scene["narration"] = _honor(str(scene.get("narration") or ""), instruction)
        if scene.get("headline") is not None or part == 0:
            scene["headline"] = _honor(str(scene.get("headline") or ""), instruction, 80)
        scenes[part] = scene
        reel["scenes"] = scenes
        if "reel" in doc:
            doc["reel"] = reel
        else:
            doc.update(reel)
        return
    if kind in {"carousel", "linkedin_doc"}:
        slides = _list(doc.get("slides"))
        slide = dict(slides[part])
        slide["title"] = _honor(str(slide.get("title") or ""), instruction, 70)
        if slide.get("body"):
            slide["body"] = _honor(str(slide.get("body") or ""), instruction, 280)
        slides[part] = slide
        doc["slides"] = slides
        return
    if kind == "image_post":
        slide = dict(doc.get("slide") or {})
        slide["title"] = _honor(str(slide.get("title") or ""), instruction, 70)
        if slide.get("body"):
            slide["body"] = _honor(str(slide.get("body") or ""), instruction, 280)
        doc["slide"] = slide
        return
    if kind == "thread":
        posts = _list(doc.get("posts"))
        post = dict(posts[part])
        post["text"] = _honor(str(post.get("text") or ""), instruction, 1000)
        posts[part] = post
        doc["posts"] = posts
        return
    if kind == "linkedin":
        if part == 0:
            doc["hook_line"] = _honor(str(doc.get("hook_line") or ""), instruction)
        else:
            doc["text"] = _honor(str(doc.get("text") or ""), instruction, 3000)
        return
    if kind == "blog":
        if part == 0:
            doc["title"] = _honor(str(doc.get("title") or ""), instruction)
        else:
            doc["markdown"] = _honor(str(doc.get("markdown") or ""), instruction)
        return
    if kind == "yt_long":
        if part == 0:
            doc["title"] = _honor(str(doc.get("title") or ""), instruction)
            return
        script = _list(doc.get("script"))
        section = dict(script[part - 1])
        section["narration"] = _honor(str(section.get("narration") or ""), instruction)
        script[part - 1] = section
        doc["script"] = script
        return
    if kind == "thumbnail":
        variants = _list(doc.get("variants"))
        variant = dict(variants[part])
        variant["hook_text"] = _honor(str(variant.get("hook_text") or ""), instruction)
        variants[part] = variant
        doc["variants"] = variants
        return
    raise ValueError(f"unknown asset kind {kind!r}")


def _apply_model(kind: str, doc: dict[str, Any], instruction: str, part: int) -> None:
    chat, _reasoner = llm_pair()
    current = _extract_part(kind, doc, part)
    prompt = (
        "Rewrite only this draft part as JSON. Keep identity fields such as id, type, "
        "kind, and layout. Change the wording so it follows the instruction. "
        "Do not return any other scene, slide, or post.\n"
        f"Instruction: {instruction}\n"
        f"Part: {json.dumps(current)}"
    )
    if kind == "reel":
        updated = structured(chat, _SceneOut, [HumanMessage(content=prompt)], node="scene_regen")
        merged = {**current, **updated.model_dump(exclude_none=True)}
        merged["id"] = current.get("id")
        merged["type"] = current.get("type")
        _store_part(kind, doc, part, merged)
        return
    if kind in {"carousel", "linkedin_doc", "image_post"}:
        updated = structured(chat, _SlideOut, [HumanMessage(content=prompt)], node="part_regen")
        merged = {**current, **updated.model_dump(exclude_none=True)}
        merged["kind"] = current.get("kind")
        _store_part(kind, doc, part, merged)
        return
    updated = structured(chat, _TextOut, [HumanMessage(content=prompt)], node="part_regen")
    patch = updated.model_dump(exclude_none=True)
    merged = {**current, **patch}
    _store_part(kind, doc, part, merged)


def _extract_part(kind: str, doc: dict[str, Any], part: int) -> dict[str, Any]:
    if kind == "reel":
        reel = dict(doc.get("reel") or doc)
        return dict(_list(reel.get("scenes"))[part])
    if kind in {"carousel", "linkedin_doc"}:
        return dict(_list(doc.get("slides"))[part])
    if kind == "image_post":
        return dict(doc.get("slide") or {})
    if kind == "thread":
        return dict(_list(doc.get("posts"))[part])
    if kind == "linkedin":
        if part == 0:
            return {"hook_line": doc.get("hook_line"), "text": doc.get("hook_line")}
        return {"text": doc.get("text")}
    if kind == "blog":
        if part == 0:
            return {"title": doc.get("title"), "text": doc.get("title")}
        return {"markdown": doc.get("markdown"), "text": doc.get("markdown")}
    if kind == "yt_long":
        if part == 0:
            return {"title": doc.get("title"), "text": doc.get("title")}
        return dict(_list(doc.get("script"))[part - 1])
    if kind == "thumbnail":
        return dict(_list(doc.get("variants"))[part])
    raise ValueError(f"unknown asset kind {kind!r}")


def _store_part(kind: str, doc: dict[str, Any], part: int, value: dict[str, Any]) -> None:
    if kind == "reel":
        reel = dict(doc.get("reel") or doc)
        scenes = _list(reel.get("scenes"))
        current = dict(scenes[part])
        current.update({key: value[key] for key in value if key in current or key in {"narration", "headline", "caption"}})
        if value.get("text") and not value.get("narration"):
            current["narration"] = value["text"]
        scenes[part] = current
        reel["scenes"] = scenes
        if "reel" in doc:
            doc["reel"] = reel
        else:
            doc.update(reel)
        return
    if kind in {"carousel", "linkedin_doc"}:
        slides = _list(doc.get("slides"))
        current = dict(slides[part])
        for key in ("title", "body", "alt"):
            if value.get(key):
                current[key] = value[key]
        slides[part] = current
        doc["slides"] = slides
        return
    if kind == "image_post":
        current = dict(doc.get("slide") or {})
        for key in ("title", "body", "alt"):
            if value.get(key):
                current[key] = value[key]
        doc["slide"] = current
        return
    if kind == "thread":
        posts = _list(doc.get("posts"))
        current = dict(posts[part])
        if value.get("text"):
            current["text"] = str(value["text"])[:1000]
        posts[part] = current
        doc["posts"] = posts
        return
    if kind == "linkedin":
        if part == 0:
            doc["hook_line"] = str(value.get("hook_line") or value.get("text") or doc.get("hook_line"))
        elif value.get("text"):
            doc["text"] = str(value["text"])[:3000]
        return
    if kind == "blog":
        if part == 0:
            doc["title"] = str(value.get("title") or value.get("text") or doc.get("title"))
        elif value.get("markdown") or value.get("text"):
            doc["markdown"] = str(value.get("markdown") or value.get("text"))
        return
    if kind == "yt_long":
        if part == 0:
            doc["title"] = str(value.get("title") or value.get("text") or doc.get("title"))
            return
        script = _list(doc.get("script"))
        current = dict(script[part - 1])
        if value.get("narration") or value.get("text"):
            current["narration"] = str(value.get("narration") or value.get("text"))
        script[part - 1] = current
        doc["script"] = script
        return
    if kind == "thumbnail":
        variants = _list(doc.get("variants"))
        current = dict(variants[part])
        if value.get("hook_text") or value.get("text"):
            current["hook_text"] = str(value.get("hook_text") or value.get("text"))
        variants[part] = current
        doc["variants"] = variants
        return
    raise ValueError(f"unknown asset kind {kind!r}")
