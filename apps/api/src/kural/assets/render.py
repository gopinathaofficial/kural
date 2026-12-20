"""Render stills, PDFs, and optional FLUX illustrations for assets."""

from __future__ import annotations

import asyncio
import hashlib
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


def _resolve_mp4(data_dir: Path, mp4_path: str) -> Path | None:
    candidate = Path(mp4_path)
    if not candidate.is_file():
        candidate = data_dir / mp4_path
    if candidate.is_file() and candidate.stat().st_size >= 8:
        return candidate
    return None


def latest_version(session: Session, asset: Asset) -> AssetVersion | None:
    from sqlalchemy import select

    return session.scalars(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id, AssetVersion.version == asset.current_version
        )
    ).first()


def _manifest(
    job_id: str, version: AssetVersion, files: list[dict[str, Any]], data_dir: Path
) -> dict[str, Any]:
    hashed = []
    for item in files:
        path = Path(str(item.get("path") or ""))
        resolved = path if path.is_file() else data_dir / path
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest() if resolved.is_file() else None
        if digest is None:
            raise RuntimeError(f"Rendered file is missing: {item.get('path')}")
        hashed.append({
            **item,
            "sha256": digest,
            "role": item.get("kind") or item.get("role") or "artifact",
        })
    return {
        "job_id": job_id,
        "asset_version_id": version.id,
        "version": version.version,
        "files": hashed,
    }


async def render_asset(
    session: Session,
    asset: Asset,
    version: AssetVersion | None = None,
    job_id: str = "",
) -> dict[str, Any]:
    version = version or latest_version(session, asset)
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
        if not files:
            raise RuntimeError("Renderer produced no stills.")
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
    return _manifest(job_id or f"asset-{asset.id}-v{version.version}", version, files, data_dir)


async def _prepare_reel_voice(
    session: Session, reel: dict[str, Any], job_id: str, data_dir: Path
) -> dict[str, Any]:
    from sqlalchemy import select

    from kural.db.models import VoiceProfile, VoiceSample
    from kural.voice.synth import synthesize_reel

    meta = dict(reel.get("meta") or {})
    voice = str(meta.get("voice") or "")
    profile = session.get(VoiceProfile, voice) if voice else None
    if profile is None:
        return reel
    prepared = dict(reel)
    if (profile.engine or "kokoro") == "kokoro":
        meta["voice"] = profile.base_voice or "am_michael"
        prepared["meta"] = meta
        return prepared
    samples = session.scalars(select(VoiceSample).where(VoiceSample.profile_id == profile.id)).all()
    job_dir = data_dir / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    await synthesize_reel(
        {
            "id": profile.id,
            "engine": profile.engine,
            "default_emotion": profile.default_emotion,
            "emotion_params": profile.emotion_params,
            "lexicon": profile.lexicon,
        },
        reel,
        job_dir,
        samples=[{"path": sample.path, "emotion": sample.emotion, "qa": sample.qa} for sample in samples],
    )
    meta["audioMode"] = "prebuilt"
    prepared["meta"] = meta
    return prepared


async def render_reel_revision(
    session: Session, asset: Asset, version: AssetVersion, job_id: str
) -> dict[str, Any]:
    from kural.render.client import HttpRenderer
    from kural.render.qa import run_qa

    settings = get_settings()
    data_dir = Path(settings.data_dir)
    reel = dict(version.doc or {}).get("reel")
    if not isinstance(reel, dict):
        raise RuntimeError("Reel revision is missing its composition document.")
    from kural.reel.schema import require_valid_reel

    try:
        require_valid_reel(reel)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    reel = await _prepare_reel_voice(session, reel, job_id, data_dir)
    result = HttpRenderer(settings).render(job_id, reel)
    if result.status != "done" or not result.mp4_path:
        raise RuntimeError(result.error or "Reel render failed.")
    mp4 = await asyncio.to_thread(_resolve_mp4, data_dir, result.mp4_path)
    if mp4 is None:
        raise RuntimeError("Reel render produced no usable MP4.")
    qa = run_qa(mp4, target_seconds=None)
    if not qa.get("passed"):
        failed = [
            f"{item.get('name')}: {item.get('detail')}"
            for item in qa.get("checks") or []
            if isinstance(item, dict) and not item.get("passed")
        ]
        detail = "; ".join(failed) if failed else "Reel QA failed."
        raise RuntimeError(detail if detail.startswith("Reel QA failed") else f"Reel QA failed: {detail}")
    files = [{
        "path": result.mp4_path,
        "url": f"/api/files/{result.mp4_path}",
        "kind": "mp4",
        "role": "video",
    }]
    version.files = list(files)
    session.add(version)
    session.flush()
    manifest = _manifest(job_id, version, files, data_dir)
    manifest["qa"] = qa
    return manifest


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
    except Exception as exc:
        raise RuntimeError(f"Still renderer failed: {exc}") from exc
    raise RuntimeError("Still renderer returned no files.")


async def _assemble_pdf(png_paths: list[str], out: Path) -> None:
    settings = get_settings()
    data_dir = Path(settings.data_dir)

    def resolve(path: str | Path) -> Path:
        candidate = Path(path)
        if candidate.is_file() or candidate.is_absolute():
            return candidate
        return data_dir / candidate

    pages = [str(resolve(item)) for item in png_paths]
    target = resolve(out)
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.renderer_url.rstrip('/')}/pdf",
                json={"jobId": target.parent.name, "pages": pages, "out": str(target)},
            )
            resp.raise_for_status()
            exists = await asyncio.to_thread(lambda: out.is_file() and out.stat().st_size > 32)
            if exists:
                return
    except Exception as exc:
        raise RuntimeError(f"PDF renderer failed: {exc}") from exc
    raise RuntimeError("PDF renderer produced no usable document.")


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
