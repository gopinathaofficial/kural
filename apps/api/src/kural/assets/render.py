"""Render stills, PDFs, and optional FLUX illustrations for assets."""

from __future__ import annotations

import asyncio
import io
import zipfile
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import get_settings
from kural.db.models import Asset, AssetVersion
from kural.gpu.client import GpuClient

STYLE_SUFFIX = (
    "clean flat tech illustration, isometric, soft gradients, "
    "brand colors {primary} and {accent2}, "
    "no text, high contrast, minimal"
)


def latest_version(session: Session, asset: Asset) -> AssetVersion | None:
    from sqlalchemy import select

    return session.scalars(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
        )
    ).first()


async def render_asset(session: Session, asset: Asset) -> dict[str, Any]:
    version = latest_version(session, asset)
    if version is None:
        raise RuntimeError("asset has no versions")
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    out_dir = data_dir / "posts" / asset.id / f"v{version.version}"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        out_dir = Path("data") / "posts" / asset.id / f"v{version.version}"
        out_dir.mkdir(parents=True, exist_ok=True)
    doc = dict(version.doc or {})
    files: list[dict[str, Any]] = []
    if asset.kind in {"carousel", "linkedin_doc", "image_post", "thumbnail"}:
        files = await _render_stills(asset, doc, out_dir)
        if asset.kind in {"carousel", "linkedin_doc"}:
            pdf_path = out_dir / "deck.pdf"
            await _assemble_pdf([item["path"] for item in files], pdf_path)
            files.append(
                {
                    "path": _rel(pdf_path, data_dir),
                    "url": f"/api/files/{_rel(pdf_path, data_dir)}",
                    "kind": "pdf",
                }
            )
        zip_path = out_dir / "slides.zip"
        _zip_pngs(out_dir, zip_path)
        files.append(
            {
                "path": _rel(zip_path, data_dir),
                "url": f"/api/files/{_rel(zip_path, data_dir)}",
                "kind": "zip",
            }
        )
    version.files = list(files)
    session.add(version)
    session.flush()
    return {"files": files, "dir": str(out_dir)}


async def generate_illustration(
    prompt: str,
    *,
    width: int = 1024,
    height: int = 1024,
    seed: int | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    image_id = str(ULID())
    rel = f"images/{image_id}.png"
    out = Path(settings.data_dir) / rel
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        out = Path("data") / rel
        out.parent.mkdir(parents=True, exist_ok=True)
    styled = f"{prompt.strip()}, {STYLE_SUFFIX.format(primary='#2E5BFF', accent2='#10B981')}"
    result = await GpuClient().generate_image(
        styled, width=width, height=height, steps=4, seed=seed, out_path=str(out)
    )
    result["url"] = f"/api/files/{rel}"
    result["path"] = rel
    return result


async def _render_stills(asset: Asset, doc: dict[str, Any], out_dir: Path) -> list[dict[str, Any]]:
    settings = get_settings()
    items: list[dict[str, Any]] = []
    composition = "Slide"
    if asset.kind == "carousel":
        slides_raw = doc.get("slides")
        slides = slides_raw if isinstance(slides_raw, list) else []
        for index, slide in enumerate(slides):
            items.append(
                {
                    "props": {
                        "slide": slide,
                        "index": index,
                        "total": len(slides),
                        "brand": None,
                    },
                    "out": str(out_dir / f"slide-{index + 1:02d}.png"),
                    "alt": str(slide.get("alt") or "") if isinstance(slide, dict) else "",
                }
            )
        composition = "Slide"
    elif asset.kind == "linkedin_doc":
        slides_raw = doc.get("slides")
        slides = slides_raw if isinstance(slides_raw, list) else []
        for index, slide in enumerate(slides):
            items.append(
                {
                    "props": {"slide": slide, "index": index, "total": len(slides)},
                    "out": str(out_dir / f"slide-{index + 1:02d}.png"),
                    "alt": str(slide.get("alt") or "") if isinstance(slide, dict) else "",
                }
            )
    elif asset.kind == "image_post":
        slide_raw = doc.get("slide")
        slide = slide_raw if isinstance(slide_raw, dict) else {}
        size = str(doc.get("size") or "1080x1350")
        items.append(
            {
                "props": {
                    "slide": slide,
                    "template": doc.get("template"),
                    "size": size,
                    "index": 0,
                    "total": 1,
                },
                "out": str(out_dir / "slide-01.png"),
                "alt": str(slide.get("alt") or ""),
            }
        )
        composition = "ImagePost"
    elif asset.kind == "thumbnail":
        variants_raw = doc.get("variants")
        variants = variants_raw if isinstance(variants_raw, list) else []
        composition = "Thumbnail"
        for index, variant in enumerate(variants):
            items.append(
                {
                    "props": {"variant": variant, "format": "youtube"},
                    "out": str(out_dir / f"slide-{index + 1:02d}.png"),
                    "alt": str(variant.get("hook_text") or "thumbnail")
                    if isinstance(variant, dict)
                    else "thumbnail",
                }
            )
    payload = {
        "jobId": f"post-{asset.id}-v{asset.current_version}",
        "composition": composition,
        "items": [{"props": item["props"], "out": item["out"]} for item in items],
    }
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            url = f"{settings.renderer_url.rstrip('/')}/still/batch"
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            body = resp.json()
        rendered = body.get("files") if isinstance(body, dict) else None
        files: list[dict[str, Any]] = []
        if isinstance(rendered, list):
            for index, item in enumerate(rendered):
                path = str(item.get("path") or items[index]["out"])
                rel = _rel(Path(path), Path(settings.data_dir))
                files.append(
                    {
                        "path": rel,
                        "url": f"/api/files/{rel}",
                        "width": item.get("width"),
                        "height": item.get("height"),
                        "alt": items[index]["alt"] if index < len(items) else "",
                    }
                )
            return files
    except Exception:
        pass
    return _fallback_pngs(items, Path(settings.data_dir))


def _fallback_pngs(items: list[dict[str, Any]], data_dir: Path) -> list[dict[str, Any]]:
    from kural.gpu.client import _write_gradient_png

    files: list[dict[str, Any]] = []
    for item in items:
        path = Path(str(item["out"]))
        _write_gradient_png(str(path), 1080, 1350)
        rel = _rel(path, data_dir)
        files.append(
            {
                "path": rel,
                "url": f"/api/files/{rel}",
                "width": 1080,
                "height": 1350,
                "alt": item.get("alt") or "",
            }
        )
    return files


async def _assemble_pdf(png_paths: list[str], out: Path) -> None:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.renderer_url.rstrip('/')}/pdf",
                json={"jobId": out.parent.name, "pages": png_paths, "out": str(out)},
            )
            resp.raise_for_status()
            exists = await asyncio.to_thread(out.is_file)
            if exists:
                return
    except Exception:
        pass
    _minimal_pdf(png_paths, out)


def _minimal_pdf(png_paths: list[str], out: Path) -> None:
    # Tiny valid PDF with one empty page per image when the renderer is down.
    pages = max(1, len(png_paths))
    kids = " ".join(f"{3 + i} 0 R" for i in range(pages))
    objects = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {pages} >> endobj\n",
    ]
    for i in range(pages):
        objects.append(
            f"{3 + i} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 810 1012] >> endobj\n"
        )
    body = "".join(objects)
    out.write_text("%PDF-1.1\n" + body + "trailer << /Root 1 0 R >>\n%%EOF\n", encoding="latin1")


def _zip_pngs(folder: Path, zip_path: Path) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for png in sorted(folder.glob("slide-*.png")):
            archive.write(png, png.name)
        pdf = folder / "deck.pdf"
        if pdf.is_file():
            archive.write(pdf, pdf.name)
    zip_path.write_bytes(buffer.getvalue())


def _rel(path: Path, data_dir: Path) -> str:
    try:
        return str(path.resolve().relative_to(data_dir.resolve()))
    except Exception:
        text = str(path)
        marker = "/data/"
        if marker in text:
            return text.split(marker, 1)[1]
        return path.name
