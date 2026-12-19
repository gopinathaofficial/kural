"""Idempotent studio defaults: brand kit, persona, and stock male Kokoro voice."""

from __future__ import annotations

from sqlalchemy import select
from ulid import ULID

from kural.db.models import BrandKit, Persona, VoiceProfile
from kural.db.session import session_scope

DEFAULT_PILLARS: list[dict[str, str]] = [
    {"key": "frontend", "label": "Frontend", "accent": "#2E5BFF", "icon": "globe"},
    {"key": "backend", "label": "Backend", "accent": "#10B981", "icon": "server"},
    {"key": "system_design", "label": "System Design", "accent": "#8B5CF6", "icon": "layers"},
    {"key": "dsa", "label": "DSA", "accent": "#F59E0B", "icon": "code"},
    {"key": "ai_ml", "label": "AI/ML", "accent": "#EC4899", "icon": "cpu"},
    {"key": "infra", "label": "Infra/DevOps", "accent": "#0EA5E9", "icon": "cloud"},
    {"key": "databases", "label": "Databases", "accent": "#EF4444", "icon": "database"},
]


def seed() -> None:
    with session_scope() as session:
        existing_brand = session.scalars(select(BrandKit).where(BrandKit.active.is_(True))).first()
        if existing_brand is None:
            session.add(
                BrandKit(
                    id=str(ULID()),
                    name="Gopinath",
                    handle="@gopinath",
                    mark="G/",
                    colors={
                        "primary": "#2E5BFF",
                        "accent2": "#10B981",
                        "ink": "#111827",
                        "bg": "#F6F7F9",
                        "card": "#FFFFFF",
                    },
                    fonts={"sans": "Inter", "display": "Space Grotesk", "mono": "JetBrains Mono"},
                    caption_style="karaoke",
                    watermark={"enabled": True, "position": "br", "opacity": 0.35},
                    intro={"enabled": False, "duration_s": 0.8, "sting_path": None},
                    outro={"enabled": False, "duration_s": 1.2, "sting_path": None},
                    pillars=DEFAULT_PILLARS,
                    version=1,
                    active=True,
                )
            )
        if session.get(Persona, "default") is None:
            session.add(
                Persona(
                    id="default",
                    tone="clear, practical, slightly informal",
                    audience="working developers learning systems in public",
                    do=["explain the why", "use concrete examples"],
                    dont=["hype", "vague claims"],
                    banned_phrases=[],
                    sample_posts=[],
                    signature_cta="Follow for more simple explanations.",
                )
            )
        existing_voice = session.scalars(
            select(VoiceProfile).where(VoiceProfile.is_default.is_(True))
        ).first()
        if existing_voice is None:
            session.add(
                VoiceProfile(
                    id=str(ULID()),
                    name="Stock male (Kokoro)",
                    engine="kokoro",
                    base_voice="am_michael",
                    default_emotion="neutral",
                    emotion_params={},
                    lexicon=[],
                    is_default=True,
                )
            )
