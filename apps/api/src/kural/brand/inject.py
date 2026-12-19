"""Copy the active brand kit onto a reel document before render."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from kural.brand.repo import get_active, kit_to_out
from kural.brand.schema import BrandKitOut


def brand_payload(kit: BrandKitOut) -> dict[str, Any]:
    return kit.model_dump(by_alias=True)


def inject_brand(reel: dict[str, Any], kit: BrandKitOut) -> dict[str, Any]:
    doc = dict(reel)
    meta = dict(doc.get("meta") or {})
    meta["brand"] = brand_payload(kit)
    meta["brandVersion"] = kit.version
    meta["handle"] = kit.handle
    doc["meta"] = meta
    return doc


def inject_active_brand(session: Session, reel: dict[str, Any]) -> dict[str, Any]:
    kit = kit_to_out(get_active(session))
    return inject_brand(reel, kit)
