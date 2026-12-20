"""Write revision-bound text exports. Missing files are failures."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from kural.assets.schema import TEXT_FORMATS
from kural.config import get_settings
from kural.db.models import Asset, AssetVersion


def export_text_revision(
    session: Session, asset: Asset, version: AssetVersion
) -> dict[str, Any]:
    if asset.kind not in TEXT_FORMATS:
        raise RuntimeError("This format uses rendered media, not a text export.")
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    out_dir = data_dir / "posts" / asset.id / f"v{version.version}"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        out_dir = Path("data") / "posts" / asset.id / f"v{version.version}"
        out_dir.mkdir(parents=True, exist_ok=True)
    doc = dict(version.doc or {})
    files = _write_text_files(asset.kind, doc, out_dir, data_dir)
    if not files:
        raise RuntimeError("Text export produced no files.")
    for item in files:
        path = _resolve(data_dir, str(item["path"]))
        if not path.is_file() or path.stat().st_size < 1:
            raise RuntimeError(f"Exported file is missing: {item['path']}")
        item["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        item["role"] = item.get("kind") or "text"
    version.files = list(files)
    version.manifest = {
        "asset_version_id": version.id,
        "version": version.version,
        "files": files,
    }
    session.add(version)
    session.flush()
    return dict(version.manifest)


def require_artifact_files(version: AssetVersion, data_dir: Path | None = None) -> list[dict[str, Any]]:
    root = data_dir or Path(get_settings().data_dir)
    files = [dict(item) for item in (version.files or []) if isinstance(item, dict)]
    if not files:
        raise RuntimeError("No export artifacts are stored for this revision.")
    verified: list[dict[str, Any]] = []
    for item in files:
        path = _resolve(root, str(item.get("path") or ""))
        if not path.is_file() or path.stat().st_size < 1:
            raise RuntimeError(f"Exported file is missing: {item.get('path')}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected = item.get("sha256")
        if expected and expected != digest:
            raise RuntimeError(f"Exported file hash mismatch: {item.get('path')}")
        verified.append({**item, "sha256": digest})
    return verified


def _write_text_files(
    kind: str, doc: dict[str, Any], out_dir: Path, data_dir: Path
) -> list[dict[str, Any]]:
    written: list[tuple[str, str, str]] = []
    if kind == "blog":
        slug = str(doc.get("slug") or "draft").strip() or "draft"
        title = str(doc.get("title") or "")
        markdown = str(doc.get("markdown") or "")
        body = f"# {title}\n\n{markdown}".strip() + "\n"
        written.append((f"{slug}.md", body, "markdown"))
        written.append((f"{slug}.txt", body, "text"))
    elif kind == "thread":
        posts = doc.get("posts") if isinstance(doc.get("posts"), list) else []
        lines = []
        for index, post in enumerate(posts):
            text = post.get("text") if isinstance(post, dict) else ""
            lines.append(f"{index + 1}/ {text}".rstrip())
        written.append(("thread.txt", "\n\n".join(lines).strip() + "\n", "text"))
    elif kind == "linkedin":
        hook = str(doc.get("hook_line") or "")
        text = str(doc.get("text") or "")
        written.append(("linkedin.txt", f"{hook}\n\n{text}\n", "text"))
    elif kind == "yt_long":
        title = str(doc.get("title") or "")
        description = str(doc.get("description") or "")
        script = doc.get("script") if isinstance(doc.get("script"), list) else []
        chunks = [title, description]
        for section in script:
            if not isinstance(section, dict):
                continue
            chunks.append(f"{section.get('title') or 'Section'}\n{section.get('narration') or ''}")
        written.append(("script.txt", "\n\n".join(part for part in chunks if part).strip() + "\n", "script"))
    files: list[dict[str, Any]] = []
    for name, content, kind_name in written:
        if not content.strip():
            raise RuntimeError("Text export was empty.")
        path = out_dir / name
        path.write_text(content, encoding="utf-8")
        rel = _rel(path, data_dir)
        files.append({"path": rel, "url": f"/api/files/{rel}", "kind": kind_name})
    return files


def _resolve(data_dir: Path, path: str) -> Path:
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    return data_dir / path


def _rel(path: Path, data_dir: Path) -> str:
    try:
        return str(path.resolve().relative_to(data_dir.resolve()))
    except Exception:
        text = str(path)
        marker = "/data/"
        if marker in text:
            return text.split(marker, 1)[1]
        return path.name
