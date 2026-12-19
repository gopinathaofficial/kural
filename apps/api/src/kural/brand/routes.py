"""Brand kit, logo/sting upload, and template gallery routes."""

from __future__ import annotations

import io
import wave
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from kural.brand.repo import (
    get_active,
    kit_to_out,
    list_templates,
    template_to_out,
    update,
    upsert_template,
)
from kural.brand.schema import BrandKitIn, BrandKitOut, TemplateIn
from kural.brand.uploads import read_multipart_file
from kural.config import get_settings
from kural.db.session import session_scope

router = APIRouter(tags=["brand"])

LOGO_MAX_BYTES = 2 * 1024 * 1024
STING_MAX_SECONDS = 3.0


def _brand_dir() -> Path:
    path = Path(get_settings().data_dir) / "brand"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _suffix_for_logo(filename: str, mime: str) -> str:
    lower = filename.lower()
    if lower.endswith(".svg") or mime in {"image/svg+xml", "image/svg"}:
        return ".svg"
    if lower.endswith(".png") or mime == "image/png":
        return ".png"
    raise HTTPException(400, "logo must be svg or png")


def _suffix_for_sting(filename: str, mime: str) -> str:
    lower = filename.lower()
    if lower.endswith(".wav") or mime in {"audio/wav", "audio/x-wav", "audio/wave"}:
        return ".wav"
    if lower.endswith(".mp3") or mime in {"audio/mpeg", "audio/mp3"}:
        return ".mp3"
    raise HTTPException(400, "sting must be wav or mp3")


def _wav_duration(data: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(data), "rb") as handle:
            frames = handle.getnframes()
            rate = handle.getframerate() or 1
            return frames / float(rate)
    except Exception:
        return None


def _mp3_duration_guess(data: bytes) -> float | None:
    # Conservative size gate: 3 s of 320 kbps audio is about 120 KB.
    if len(data) > 400_000:
        return 3.1
    return None


def _kit_json(kit: BrandKitOut) -> dict[str, object]:
    return kit.model_dump(by_alias=True)


@router.get("/brand")
def get_brand() -> dict[str, object]:
    with session_scope() as session:
        return _kit_json(kit_to_out(get_active(session)))


@router.patch("/brand")
def patch_brand(body: BrandKitIn) -> dict[str, object]:
    if body.mark is not None and len(body.mark) > 3:
        raise HTTPException(400, "mark must be at most 3 characters")
    with session_scope() as session:
        kit = get_active(session)
        updated = update(session, kit.id, body)
        return _kit_json(kit_to_out(updated))


@router.post("/brand/logo")
async def upload_logo(request: Request) -> dict[str, str]:
    filename, mime, payload = await read_multipart_file(request)
    if len(payload) > LOGO_MAX_BYTES:
        raise HTTPException(400, "logo must be at most 2 MB")
    suffix = _suffix_for_logo(filename, mime)
    if suffix == ".png" and not payload.startswith(b"\x89PNG"):
        raise HTTPException(400, "logo must be svg or png")
    svg_head = payload[:2048].lower()
    if suffix == ".svg" and b"<svg" not in svg_head and b"<svg" not in payload.lower():
        raise HTTPException(400, "logo must be svg or png")
    target = _brand_dir() / f"logo{suffix}"
    target.write_bytes(payload)
    rel = f"brand/logo{suffix}"
    with session_scope() as session:
        kit = get_active(session)
        update(session, kit.id, {"logo_path": rel})
    return {"logo_path": rel, "url": "/api/brand/logo"}


@router.get("/brand/logo")
def get_logo() -> FileResponse:
    with session_scope() as session:
        kit = get_active(session)
        rel = kit.logo_path
    if not rel:
        raise HTTPException(404, "no logo uploaded")
    path = Path(get_settings().data_dir) / rel
    if not path.is_file():
        raise HTTPException(404, "logo file missing")
    media = "image/svg+xml" if path.suffix == ".svg" else "image/png"
    return FileResponse(path, media_type=media)


@router.post("/brand/sting")
async def upload_sting(request: Request) -> dict[str, str]:
    filename, mime, payload = await read_multipart_file(request)
    suffix = _suffix_for_sting(filename, mime)
    duration = _wav_duration(payload) if suffix == ".wav" else _mp3_duration_guess(payload)
    if duration is not None and duration > STING_MAX_SECONDS:
        raise HTTPException(400, "sting must be at most 3 seconds")
    target = _brand_dir() / f"sting{suffix}"
    target.write_bytes(payload)
    rel = f"brand/sting{suffix}"
    with session_scope() as session:
        kit = get_active(session)
        intro = dict(kit.intro or {})
        intro["sting_path"] = rel
        update(session, kit.id, {"intro": intro})
    return {"sting_path": rel}


@router.get("/templates")
def get_templates(kind: str | None = Query(default=None)) -> list[dict[str, object]]:
    with session_scope() as session:
        rows = list_templates(session, kind)
        return [template_to_out(row).model_dump(by_alias=True) for row in rows]


@router.put("/templates/{template_id}")
def put_template(template_id: str, body: TemplateIn) -> dict[str, object]:
    with session_scope() as session:
        row = upsert_template(session, template_id, name=body.name, spec=body.spec)
        return template_to_out(row).model_dump(by_alias=True)
