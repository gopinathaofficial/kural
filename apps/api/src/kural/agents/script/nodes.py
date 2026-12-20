"""Script subgraph nodes."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from kural.agents.research.state import Brief, ResearchReport
from kural.agents.script.prompts import render_prompt
from kural.agents.script.state import (
    Captions,
    CriticScores,
    HookList,
    HookScores,
    ScriptDraft,
    ScriptState,
)
from kural.config import Settings
from kural.llm.budget import BudgetExceeded, current_budget
from kural.llm.client import StructuredOutputError, structured
from kural.reel.schema import (
    ICON_NAMES,
    PATTERN_PURPOSES,
    ReelDoc,
    narration_word_count,
    within_word_budget,
    word_budget_bounds,
)


def _perf_hints() -> dict[str, Any]:
    try:
        from kural.analytics.memory import hints_dict

        return hints_dict()
    except Exception:
        return {}


def make_hook_generator(chat: Any, reasoner: Any) -> Callable[[ScriptState], dict[str, Any]]:
    def hook_generator(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        report = _report(state)
        prompt = render_prompt(
            "hooks.j2",
            topic=brief.topic,
            audience=brief.audience,
            angle=brief.angle,
            summary=report.summary,
            key_facts=[fact.claim for fact in report.key_facts],
            perf_hints=_perf_hints(),
        )
        try:
            hooks = structured(
                chat, HookList, [HumanMessage(content=prompt)], node="hook_generator"
            )
            score_prompt = render_prompt(
                "hook_score.j2",
                topic=brief.topic,
                audience=brief.audience,
                hooks=[
                    {"index": index, "style": hook.style, "text": hook.text}
                    for index, hook in enumerate(hooks.hooks)
                ],
            )
            scores = structured(
                reasoner,
                HookScores,
                [HumanMessage(content=score_prompt)],
                node="hook_scorer",
            )
            best_index = _best_hook_index(scores, len(hooks.hooks))
            chosen = hooks.hooks[best_index]
            stored = [hook.model_dump() for hook in hooks.hooks]
        except (BudgetExceeded, StructuredOutputError, ValidationError):
            chosen_dump = {
                "style": "curiosity_gap",
                "text": f"What actually happens inside {brief.topic}?",
            }
            return {
                "hooks": [chosen_dump],
                "chosen_hook": chosen_dump,
                "visited": ["hook_generator"],
            }
        return {
            "hooks": stored,
            "chosen_hook": chosen.model_dump(),
            "visited": ["hook_generator"],
        }

    return hook_generator


def make_script_writer(chat: Any) -> Callable[[ScriptState], dict[str, Any]]:
    def script_writer(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        report = _report(state)
        target, low, high = word_budget_bounds(brief.target_seconds)
        hook = (state.get("chosen_hook") or {}).get("text") or brief.topic
        prompt = render_prompt(
            "writer.j2",
            topic=brief.topic,
            audience=brief.audience,
            angle=brief.angle,
            target_seconds=brief.target_seconds,
            word_target=round(target),
            word_low=round(low),
            word_high=round(high),
            hook=hook,
            summary=report.summary,
            key_facts=[fact.claim for fact in report.key_facts],
            misconceptions=report.misconceptions,
            revision_notes=state.get("revision_notes") or "",
        )
        try:
            draft = structured(
                chat, ScriptDraft, [HumanMessage(content=prompt)], node="script_writer"
            )
            beats = [beat.model_dump() for beat in draft.beats]
        except (BudgetExceeded, StructuredOutputError):
            beats = _fallback_beats(brief.topic, str(hook))
        return {
            "beats": beats,
            "validate_attempts": 0,
            "revise": False,
            "visited": ["script_writer"],
        }

    return script_writer


def make_scene_director(chat: Any, settings: Settings) -> Callable[[ScriptState], dict[str, Any]]:
    def scene_director(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        _target, low, high = word_budget_bounds(brief.target_seconds)
        meta = {
            "slug": _slug(brief.topic),
            "brand": settings.brand,
            "handle": settings.handle,
            "category": (brief.domain_tags[0] if brief.domain_tags else "TECH").upper(),
            "title": brief.topic,
            "hashtags": ["#shorts", "#tech"],
            "voice": settings.voice,
            "speed": 1.1,
            "theme": "light",
            "hook": str((state.get("chosen_hook") or {}).get("text") or brief.topic),
        }
        catalog = [{"type": name, "purpose": purpose} for name, purpose in PATTERN_PURPOSES.items()]
        prompt = render_prompt(
            "director.j2",
            meta=json.dumps(meta),
            beats=state.get("beats") or [],
            catalog=catalog,
            schema=json.dumps(ReelDoc.model_json_schema()),
            icon_names=list(ICON_NAMES),
            validate_errors="\n".join(state.get("validate_errors") or []) or "(none)",
            word_low=round(low),
            word_high=round(high),
        )
        try:
            doc = structured(chat, ReelDoc, [HumanMessage(content=prompt)], node="scene_director")
            reel = doc.model_dump()
        except (BudgetExceeded, StructuredOutputError):
            reel = state.get("reel") or {}
        return {"reel": reel, "visited": ["scene_director"]}

    return scene_director


def make_validate() -> Callable[[ScriptState], dict[str, Any]]:
    def validate(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        attempts = int(state.get("validate_attempts") or 0) + 1
        errors: list[str] = []
        reel = state.get("reel") or {}
        try:
            doc = ReelDoc.model_validate(reel)
        except ValidationError as exc:
            errors.append(str(exc))
            doc = None
        if doc is not None:
            if any(scene.type == "metaphor" for scene in doc.scenes):
                errors.append("metaphor scenes are not generated automatically; pick a catalog pattern")
            if not within_word_budget(doc, brief.target_seconds):
                _target, low, high = word_budget_bounds(brief.target_seconds)
                errors.append(
                    "narration word count "
                    f"{narration_word_count(doc)} is outside {low:.1f}-{high:.1f}"
                )
            reel = doc.model_dump()
        return {
            "reel": reel,
            "validate_attempts": attempts,
            "validate_errors": errors,
            "reel_valid": not errors,
            "visited": ["validate"],
        }

    return validate


def make_critic(reasoner: Any) -> Callable[[ScriptState], dict[str, Any]]:
    def critic(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        report = _report(state)
        rounds = int(state.get("critic_rounds") or 0)
        prompt = render_prompt(
            "critic.j2",
            audience=brief.audience,
            summary=report.summary,
            key_facts=[fact.claim for fact in report.key_facts],
            reel=json.dumps(state.get("reel") or {}),
        )
        try:
            scores = structured(
                reasoner, CriticScores, [HumanMessage(content=prompt)], node="critic"
            )
        except (BudgetExceeded, StructuredOutputError):
            scores = CriticScores(
                hook_strength=7,
                technical_accuracy=7,
                clarity=7,
                pacing=7,
                visual_variety=7,
                cta=7,
                notes="Critic could not run; review the script manually.",
            )
        failed = scores.failed() or not state.get("reel_valid")
        if failed and rounds < 2 and _can_llm():
            return {
                "critic": scores.model_dump(),
                "critic_rounds": rounds + 1,
                "revision_notes": scores.notes or "Raise the weak scores.",
                "revise": True,
                "needs_review": False,
                "visited": ["critic"],
            }
        return {
            "critic": scores.model_dump(),
            "revise": False,
            "needs_review": failed,
            "visited": ["critic"],
        }

    return critic


def make_caption_writer(chat: Any, settings: Settings) -> Callable[[ScriptState], dict[str, Any]]:
    def caption_writer(state: ScriptState) -> dict[str, Any]:
        brief = _brief(state)
        report = _report(state)
        reel = state.get("reel")
        meta_raw = reel.get("meta") if isinstance(reel, dict) else None
        meta = meta_raw if isinstance(meta_raw, dict) else {}
        title = str(meta.get("title") or brief.topic)
        prompt = render_prompt(
            "captions.j2",
            title=title,
            topic=brief.topic,
            summary=report.summary,
            handle=settings.handle,
            sources=[
                {
                    "title": str(item.get("title") or item.get("url") or ""),
                    "url": str(item.get("url") or ""),
                }
                for item in state.get("sources") or []
            ],
        )
        try:
            captions = structured(
                chat, Captions, [HumanMessage(content=prompt)], node="caption_writer"
            )
            payload = captions.model_dump()
        except (BudgetExceeded, StructuredOutputError):
            payload = _fallback_captions(title, report.summary)
        return {"captions": payload, "visited": ["caption_writer"]}

    return caption_writer


def _brief(state: ScriptState) -> Brief:
    raw = state.get("brief") or {}
    if not raw.get("topic"):
        raw = {**raw, "topic": "untitled topic"}
    return Brief.model_validate(raw)


def _report(state: ScriptState) -> ResearchReport:
    return ResearchReport.model_validate(state.get("report") or {"summary": ""})


def _best_hook_index(scores: HookScores, count: int) -> int:
    ranked = [item for item in scores.scores if 0 <= item.index < count]
    if not ranked:
        return 0
    return max(ranked, key=lambda item: item.score).index


def _fallback_beats(topic: str, hook: str) -> list[dict[str, Any]]:
    return [
        {"role": "hook", "narration": hook, "caption": None},
        {
            "role": "problem",
            "narration": f"The tricky part of {topic} is easy to miss.",
            "caption": None,
        },
        {
            "role": "explanation",
            "narration": f"Here is the core idea behind {topic}.",
            "caption": None,
        },
        {
            "role": "example",
            "narration": "A small example makes the mechanism concrete.",
            "caption": None,
        },
        {
            "role": "takeaway",
            "narration": "Remember the mechanism, not just the name.",
            "caption": None,
        },
        {
            "role": "cta",
            "narration": "Follow for more simple tech explanations.",
            "caption": None,
        },
    ]


def _fallback_captions(title: str, summary: str) -> dict[str, Any]:
    yt_title = title if "#shorts" in title.lower() else f"{title} #shorts"
    return {
        "youtube": {"title": yt_title[:100], "description": summary},
        "instagram": {
            "caption": summary[:2200],
            "hashtags": ["#tech", "#coding", "#shorts", "#programming", "#computerscience"],
        },
    }


def _slug(topic: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in topic).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned[:60] or "reel"


def _can_llm() -> bool:
    budget = current_budget()
    return budget is None or budget.can_llm()
