"""Persona defaults and banned-phrase checks."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from kural.db.models import Persona

DEFAULT_BANNED: list[str] = [
    "delve",
    "in today's fast-paced world",
    "game-changer",
    "unlock the power",
    "revolutionize",
    "dive deep",
    "let's dive in",
]

DEFAULT_PERSONA: dict[str, Any] = {
    "id": "default",
    "tone": "friendly senior full-stack AI engineer; precise, practical, zero fluff",
    "audience": "developers from beginner to senior",
    "do": ["explain the why", "use concrete examples"],
    "dont": ["hype", "vague claims"],
    "banned_phrases": list(DEFAULT_BANNED),
    "sample_posts": [],
    "signature_cta": "Follow @gopinath for daily tech you can actually use.",
}


def persona_to_dict(row: Persona | None) -> dict[str, Any]:
    if row is None:
        return dict(DEFAULT_PERSONA)
    banned = [str(item) for item in (row.banned_phrases or [])]
    if not banned:
        banned = list(DEFAULT_BANNED)
    tone = row.tone.strip() or str(DEFAULT_PERSONA["tone"])
    audience = row.audience.strip() or str(DEFAULT_PERSONA["audience"])
    cta = row.signature_cta.strip() or str(DEFAULT_PERSONA["signature_cta"])
    if cta == "Follow for more simple explanations.":
        cta = str(DEFAULT_PERSONA["signature_cta"])
    if tone == "clear, practical, slightly informal":
        tone = str(DEFAULT_PERSONA["tone"])
    if audience == "working developers learning systems in public":
        audience = str(DEFAULT_PERSONA["audience"])
    return {
        "id": row.id,
        "tone": tone,
        "audience": audience,
        "do": list(row.do or []),
        "dont": list(row.dont or []),
        "banned_phrases": banned,
        "sample_posts": list(row.sample_posts or []),
        "signature_cta": cta,
    }


def load_persona(session: Session | None) -> dict[str, Any]:
    if session is None:
        return dict(DEFAULT_PERSONA)
    return persona_to_dict(session.get(Persona, "default"))


def banned_hits(text: str, persona: dict[str, Any] | None = None) -> list[str]:
    haystack = text.lower()
    phrases = (persona or DEFAULT_PERSONA).get("banned_phrases") or DEFAULT_BANNED
    hits: list[str] = []
    for phrase in phrases:
        needle = str(phrase).strip().lower()
        if needle and needle in haystack:
            hits.append(str(phrase))
    return hits
