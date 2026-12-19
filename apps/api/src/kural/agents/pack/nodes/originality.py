"""Flag near-duplicate sentences and banned persona phrases."""

from __future__ import annotations

import re
from typing import Any

from kural.agents.pack.state import PackState
from kural.kb.embed import cosine, keyword_embed
from kural.kb.persona import banned_hits

_SENTENCE = re.compile(r"[^.!?]+[.!?]?")
COSINE_LIMIT = 0.92
NGRAM = 12


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE.findall(text) if part.strip()]


def ngrams(text: str, n: int = NGRAM) -> set[tuple[str, ...]]:
    words = re.findall(r"[A-Za-z0-9']+", text.lower())
    if len(words) < n:
        return set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def draft_text(kind: str, doc: dict[str, Any]) -> str:
    if kind == "reel":
        reel = doc.get("reel") if isinstance(doc.get("reel"), dict) else doc
        scenes = reel.get("scenes") if isinstance(reel, dict) else []
        parts = []
        if isinstance(scenes, list):
            for scene in scenes:
                if isinstance(scene, dict):
                    parts.append(str(scene.get("narration") or ""))
        return " ".join(parts)
    if kind == "carousel":
        slides_raw = doc.get("slides")
        slides = slides_raw if isinstance(slides_raw, list) else []
        bits: list[str] = [str(doc.get("caption") or "")]
        for slide in slides:
            if isinstance(slide, dict):
                bits.append(str(slide.get("title") or ""))
                bits.append(str(slide.get("body") or ""))
                bullets = slide.get("bullets")
                if isinstance(bullets, list):
                    bits.extend(str(item) for item in bullets)
        return " ".join(bits)
    if kind == "image_post":
        slide_raw = doc.get("slide")
        slide = slide_raw if isinstance(slide_raw, dict) else {}
        return " ".join(
            [
                str(doc.get("caption") or ""),
                str(slide.get("title") or ""),
                str(slide.get("body") or ""),
            ]
        )
    if kind == "thread":
        posts_raw = doc.get("posts")
        posts = posts_raw if isinstance(posts_raw, list) else []
        return " ".join(str(post.get("text") or "") for post in posts if isinstance(post, dict))
    if kind == "linkedin":
        return str(doc.get("text") or "")
    if kind == "yt_long":
        script_raw = doc.get("script")
        script = script_raw if isinstance(script_raw, list) else []
        bits = [str(doc.get("title") or ""), str(doc.get("description") or "")]
        for section in script:
            if isinstance(section, dict):
                bits.append(str(section.get("narration") or ""))
        return " ".join(bits)
    if kind == "blog":
        return str(doc.get("markdown") or "")
    return str(doc)


def source_texts(state: PackState) -> list[str]:
    texts: list[str] = []
    report = dict(state.get("report") or {})
    texts.append(str(report.get("summary") or ""))
    for fact in report.get("key_facts") or []:
        if isinstance(fact, dict):
            texts.append(str(fact.get("claim") or ""))
        else:
            texts.append(str(fact))
    for chunk in state.get("kb_context") or []:
        if isinstance(chunk, dict):
            texts.append(str(chunk.get("text") or ""))
    for source in state.get("sources") or []:
        if isinstance(source, dict):
            texts.append(str(source.get("excerpt") or source.get("text") or ""))
    return [text for text in texts if text.strip()]


def check_originality(
    draft: str,
    sources: list[str],
    *,
    embed_fn: Any | None = None,
) -> dict[str, Any]:
    embed = embed_fn or keyword_embed
    source_ngrams: set[tuple[str, ...]] = set()
    source_vecs = [embed(text) for text in sources]
    for text in sources:
        source_ngrams |= ngrams(text)
    flagged: list[str] = []
    for sentence in split_sentences(draft):
        overlap = ngrams(sentence) & source_ngrams
        vec = embed(sentence)
        max_cos = max((cosine(vec, other) for other in source_vecs), default=0.0)
        if overlap or max_cos >= COSINE_LIMIT:
            flagged.append(sentence)
    return {"flagged": flagged, "ok": not flagged}


def originality_node(state: PackState) -> dict[str, Any]:
    drafts = dict(state.get("drafts") or {})
    persona = dict(state.get("persona") or {})
    sources = source_texts(state)
    attempts = dict(state.get("attempts") or {})
    flags: dict[str, Any] = {}
    rewrite: list[str] = []
    critiques = dict(state.get("critiques") or {})
    for kind, doc in drafts.items():
        payload = doc if isinstance(doc, dict) else {}
        text = draft_text(kind, payload)
        result = check_originality(text, sources)
        banned = banned_hits(text, persona)
        failed = (not result["ok"]) or bool(banned)
        flags[kind] = {"flagged": result["flagged"], "banned": banned, "failed": failed}
        critique = dict(critiques.get(kind) or {})
        critique["originality"] = flags[kind]
        critiques[kind] = critique
        used = int(attempts.get(kind) or 0)
        if failed and used <= 2:
            rewrite.append(kind)
    return {"originality_flags": flags, "rewrite": rewrite, "critiques": critiques}
