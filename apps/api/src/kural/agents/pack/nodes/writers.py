"""One writer per asset format."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.pack.prompts import render_prompt
from kural.agents.pack.state import PackState
from kural.agents.script.graph import run_script
from kural.assets.schema import (
    BlogDoc,
    CarouselDoc,
    ImagePostDoc,
    LinkedInPostDoc,
    ThreadDoc,
    YtLongDoc,
)
from kural.llm.client import structured

WRITER_MODELS: dict[str, type[Any]] = {
    "carousel": CarouselDoc,
    "image_post": ImagePostDoc,
    "thread": ThreadDoc,
    "linkedin": LinkedInPostDoc,
    "yt_long": YtLongDoc,
    "blog": BlogDoc,
}


def make_writer(kind: str, chat: Any, reasoner: Any) -> Any:
    def writer(state: PackState) -> dict[str, Any]:
        formats = list(state.get("formats") or [])
        rewrite = list(state.get("rewrite") or [])
        if kind not in formats:
            return {}
        if rewrite and kind not in rewrite:
            return {}
        brief = dict(state.get("brief") or {})
        report = dict(state.get("report") or {})
        persona = dict(state.get("persona") or {})
        kb_context = list(state.get("kb_context") or [])
        critiques = dict(state.get("critiques") or {})
        revision = ""
        previous = critiques.get(kind)
        if isinstance(previous, dict):
            revision = str(previous.get("notes") or previous.get("revision") or "")
        flags = dict(state.get("originality_flags") or {})
        if kind in flags:
            revision = (revision + " Rephrase in your own words.").strip()
        if kind == "reel":
            script_state = run_script(
                report,
                brief=brief,
                sources=list(state.get("sources") or []),
                chat=chat,
                reasoner=reasoner,
            )
            draft = {
                "reel": script_state.get("reel") or {},
                "captions": script_state.get("captions") or {},
            }
        else:
            prompt = render_prompt(
                f"{kind}.j2",
                report=report,
                brief=brief,
                persona=persona,
                kb_context=kb_context,
                revision_notes=revision,
                handle="@gopinath",
                perf_hints=dict(state.get("perf_hints") or {}),
            )
            model = WRITER_MODELS[kind]
            parsed = structured(
                chat,
                model,
                [HumanMessage(content=prompt)],
                node=f"pack_{kind}",
            )
            draft = parsed.model_dump()
        attempts = dict(state.get("attempts") or {})
        attempts[kind] = int(attempts.get(kind) or 0) + 1
        return {"drafts": {kind: draft}, "attempts": attempts}

    return writer
