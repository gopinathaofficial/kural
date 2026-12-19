"""List available research connectors."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from kural.config import get_settings
from kural.connectors.registry import get_connectors

router = APIRouter(tags=["connectors"])


@router.get("/connectors")
def list_connectors() -> list[dict[str, Any]]:
    settings = get_settings()
    rows: list[dict[str, Any]] = []
    for key, connector in sorted(get_connectors(settings).items()):
        rows.append({"source_type": key, "available": True, "class": type(connector).__name__})
    return rows
