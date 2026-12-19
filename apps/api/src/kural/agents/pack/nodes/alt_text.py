"""Fill alt text on every image slide."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.pack.prompts import render_prompt
from kural.agents.pack.state import PackState
from kural.assets.schema import AltTexts
from kural.llm.client import structured


def make_alt_text(chat: Any) -> Any:
    def alt_text(state: PackState) -> dict[str, Any]:
        drafts = dict(state.get("drafts") or {})
        updated: dict[str, Any] = {}
        for kind, doc in drafts.items():
            payload = dict(doc) if isinstance(doc, dict) else {}
            slides = _slides_for(kind, payload)
            if slides:
                prompt = render_prompt("alt_text.j2", slides=slides)
                parsed = structured(
                    chat,
                    AltTexts,
                    [HumanMessage(content=prompt)],
                    node="pack_alt",
                )
                by_index = {item.index: item.alt[:250] for item in parsed.items}
                for index, slide in enumerate(slides):
                    alt = by_index.get(index) or _fallback_alt(slide)
                    slide["alt"] = alt[:250]
                _write_slides(kind, payload, slides)
            updated[kind] = payload
        return {"drafts": updated}

    return alt_text


def _slides_for(kind: str, doc: dict[str, Any]) -> list[dict[str, Any]]:
    if kind in {"carousel", "linkedin_doc"}:
        slides = doc.get("slides")
        if isinstance(slides, list):
            return [dict(slide) for slide in slides if isinstance(slide, dict)]
    if kind == "image_post":
        slide = doc.get("slide")
        if isinstance(slide, dict):
            return [dict(slide)]
    return []


def _write_slides(kind: str, doc: dict[str, Any], slides: list[dict[str, Any]]) -> None:
    if kind in {"carousel", "linkedin_doc"}:
        doc["slides"] = slides
    elif kind == "image_post" and slides:
        doc["slide"] = slides[0]


def _fallback_alt(slide: dict[str, Any]) -> str:
    title = str(slide.get("title") or "slide")
    body = str(slide.get("body") or "")
    text = f"{slide.get('kind', 'slide')} graphic titled {title}. {body}".strip()
    return text[:250]
