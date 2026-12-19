"""Persistence helpers for brand kits and templates."""

from __future__ import annotations

from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.brand.defaults import (
    DEFAULT_COLORS,
    DEFAULT_FONTS,
    DEFAULT_INTRO,
    DEFAULT_OUTRO,
    DEFAULT_PILLARS,
    DEFAULT_WATERMARK,
    TEMPLATE_KINDS,
)
from kural.brand.schema import BrandKitIn, BrandKitOut, CaptionStyle, TemplateOut
from kural.db.models import BrandKit, Template


def kit_to_out(row: BrandKit) -> BrandKitOut:
    allowed = {"karaoke", "bold_pop", "minimal"}
    caption = cast(CaptionStyle, row.caption_style if row.caption_style in allowed else "karaoke")
    return BrandKitOut(
        id=row.id,
        name=row.name,
        handle=row.handle,
        mark=row.mark,
        colors=dict(row.colors or DEFAULT_COLORS),
        fonts=dict(row.fonts or DEFAULT_FONTS),
        logo_path=row.logo_path,
        caption_style=caption,
        watermark=dict(row.watermark or DEFAULT_WATERMARK),
        intro=dict(row.intro or DEFAULT_INTRO),
        outro=dict(row.outro or DEFAULT_OUTRO),
        pillars=list(row.pillars or DEFAULT_PILLARS),
        version=int(row.version or 1),
        active=bool(row.active),
    )


def template_to_out(row: Template) -> TemplateOut:
    return TemplateOut(
        id=row.id,
        kind=row.kind,
        name=row.name,
        spec=dict(row.spec or {}),
        preview_path=row.preview_path,
        brand_kit_id=row.brand_kit_id,
    )


def _new_kit() -> BrandKit:
    return BrandKit(
        id=str(ULID()),
        name="Gopinath",
        handle="@gopinath",
        mark="G/",
        colors=dict(DEFAULT_COLORS),
        fonts=dict(DEFAULT_FONTS),
        caption_style="karaoke",
        watermark=dict(DEFAULT_WATERMARK),
        intro=dict(DEFAULT_INTRO),
        outro=dict(DEFAULT_OUTRO),
        pillars=list(DEFAULT_PILLARS),
        version=1,
        active=True,
    )


def get_active(session: Session) -> BrandKit:
    row = session.scalars(select(BrandKit).where(BrandKit.active.is_(True))).first()
    if row is not None:
        return row
    row = session.scalars(select(BrandKit).order_by(BrandKit.created_at.desc())).first()
    if row is not None:
        row.active = True
        session.add(row)
        session.flush()
        return row
    created = _new_kit()
    session.add(created)
    session.flush()
    return created


def update(session: Session, kit_id: str, patch: BrandKitIn | dict[str, Any]) -> BrandKit:
    row = session.get(BrandKit, kit_id)
    if row is None:
        raise KeyError(kit_id)
    if isinstance(patch, BrandKitIn):
        data = patch.model_dump(exclude_unset=True, by_alias=False)
    else:
        data = dict(patch)
    if "name" in data and data["name"] is not None:
        row.name = str(data["name"])
    if "handle" in data and data["handle"] is not None:
        row.handle = str(data["handle"])
    if "mark" in data and data["mark"] is not None:
        mark = str(data["mark"])[:3]
        row.mark = mark
    if "colors" in data and data["colors"] is not None:
        merged = dict(row.colors or DEFAULT_COLORS)
        merged.update({str(k): str(v) for k, v in dict(data["colors"]).items()})
        row.colors = merged
    if "fonts" in data and data["fonts"] is not None:
        merged_fonts = dict(row.fonts or DEFAULT_FONTS)
        merged_fonts.update({str(k): str(v) for k, v in dict(data["fonts"]).items()})
        row.fonts = merged_fonts
    if "logo_path" in data:
        row.logo_path = data["logo_path"]
    if "caption_style" in data and data["caption_style"] is not None:
        row.caption_style = str(data["caption_style"])
    if "watermark" in data and data["watermark"] is not None:
        value = data["watermark"]
        row.watermark = value.model_dump() if hasattr(value, "model_dump") else dict(value)
    if "intro" in data and data["intro"] is not None:
        value = data["intro"]
        row.intro = value.model_dump() if hasattr(value, "model_dump") else dict(value)
    if "outro" in data and data["outro"] is not None:
        value = data["outro"]
        row.outro = value.model_dump() if hasattr(value, "model_dump") else dict(value)
    if "pillars" in data and data["pillars"] is not None:
        pillars = data["pillars"]
        row.pillars = [
            item.model_dump() if hasattr(item, "model_dump") else dict(item) for item in pillars
        ]
    if "active" in data and data["active"] is not None:
        row.active = bool(data["active"])
    row.version = int(row.version or 1) + 1
    session.add(row)
    session.flush()
    return row


def ensure_templates(session: Session) -> None:
    existing = {row.kind for row in session.scalars(select(Template)).all()}
    kit = get_active(session)
    for kind, name in TEMPLATE_KINDS:
        if kind in existing:
            continue
        session.add(
            Template(
                id=str(ULID()),
                kind=kind,
                name=name,
                spec={"kind": kind, "captionStyle": kit.caption_style},
                brand_kit_id=kit.id,
            )
        )
    session.flush()


def list_templates(session: Session, kind: str | None = None) -> list[Template]:
    ensure_templates(session)
    stmt = select(Template).order_by(Template.kind.asc(), Template.name.asc())
    if kind:
        stmt = stmt.where(Template.kind == kind)
    return list(session.scalars(stmt))


def upsert_template(
    session: Session,
    template_id: str,
    *,
    name: str,
    spec: dict[str, Any],
) -> Template:
    row = session.get(Template, template_id)
    if row is None:
        kit = get_active(session)
        row = Template(
            id=template_id,
            kind=str(spec.get("kind") or "reel"),
            name=name,
            spec=dict(spec),
            brand_kit_id=kit.id,
        )
    else:
        row.name = name
        row.spec = dict(spec)
    session.add(row)
    session.flush()
    return row
