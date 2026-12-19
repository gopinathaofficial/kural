"""Extract, chunk, embed, and store knowledge-base documents."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path

import httpx
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import get_settings
from kural.db.models import KbChunk, KbDocument
from kural.gpu.client import GpuClient
from kural.kb.embed import keyword_embed
from kural.tools.fetch import fetch_url
from kural.tools.rank import chunk_text

CHUNK_TOKENS = 500
CHUNK_OVERLAP = 80
SOURCE_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".go",
    ".rs",
    ".java",
    ".md",
    ".txt",
}


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf(path)
    if suffix == ".docx":
        return _docx(path)
    return path.read_text(encoding="utf-8", errors="replace")


def _pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def _docx(path: Path) -> str:
    from docx import Document

    document = Document(str(path))
    return "\n".join(p.text for p in document.paragraphs).strip()


def chunk_document(text: str) -> list[str]:
    return chunk_text(text, size=CHUNK_TOKENS, overlap=CHUNK_OVERLAP)


async def embed_chunks(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if settings.fake_gpu or not texts:
        return [keyword_embed(text) for text in texts]
    try:
        return await GpuClient().embed(texts)
    except Exception:
        return [keyword_embed(text) for text in texts]


async def ingest_file(
    session: Session,
    path: Path,
    *,
    title: str | None = None,
    source: str | None = None,
) -> KbDocument:
    text = extract_text(path)
    return await _store(
        session,
        kind="file",
        title=title or path.name,
        source=source or str(path),
        text=text,
        original=await asyncio.to_thread(path.read_bytes),
        filename=path.name,
    )


async def ingest_bytes(
    session: Session,
    data: bytes,
    filename: str,
    *,
    title: str | None = None,
) -> KbDocument:
    doc_id = str(ULID())
    stored = _write_upload(doc_id, filename, data)
    text = extract_text(stored)
    (stored.parent / "extracted.txt").write_text(text, encoding="utf-8")
    return await _store(
        session,
        kind="file",
        title=title or filename,
        source=filename,
        text=text,
        original=None,
        filename=filename,
        doc_id=doc_id,
        path=str(stored),
    )


def _write_upload(doc_id: str, filename: str, data: bytes) -> Path:
    root = Path(get_settings().data_dir) / "kb" / doc_id
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError:
        root = Path("data") / "kb" / doc_id
        root.mkdir(parents=True, exist_ok=True)
    target = root / filename
    target.write_bytes(data)
    return target


async def ingest_url(session: Session, url: str) -> KbDocument:
    fetched = fetch_url(url)
    text = fetched.text or ""
    return await _store(
        session,
        kind="url",
        title=fetched.title or url,
        source=url,
        text=text,
        original=text.encode("utf-8"),
        filename="page.txt",
    )


async def ingest_repo(session: Session, repo: str) -> KbDocument:
    owner_repo = repo.strip().removeprefix("https://github.com/").strip("/")
    settings = get_settings()
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "kural"}
    token = settings.github_token.get_secret_value().strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    parts: list[str] = []
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
        readme = await client.get(f"https://api.github.com/repos/{owner_repo}/readme")
        if readme.status_code == 200:
            payload = readme.json()
            import base64

            content = payload.get("content") if isinstance(payload, dict) else None
            if isinstance(content, str):
                parts.append(base64.b64decode(content).decode("utf-8", errors="replace"))
        tree = await client.get(
            f"https://api.github.com/repos/{owner_repo}/git/trees/HEAD",
            params={"recursive": "1"},
        )
        files: list[str] = []
        if tree.status_code == 200:
            payload = tree.json()
            entries = payload.get("tree") if isinstance(payload, dict) else []
            if isinstance(entries, list):
                for entry in entries:
                    if not isinstance(entry, dict) or entry.get("type") != "blob":
                        continue
                    path = str(entry.get("path") or "")
                    size = int(entry.get("size") or 0)
                    suffix = Path(path).suffix.lower()
                    docs_md = path.startswith("docs/") and path.endswith(".md")
                    source_ok = (
                        suffix in SOURCE_SUFFIXES and size <= 50_000 and path.count("/") <= 2
                    )
                    if docs_md or source_ok:
                        files.append(path)
        for path in files[:30]:
            raw = await client.get(
                f"https://api.github.com/repos/{owner_repo}/contents/{path}",
            )
            if raw.status_code != 200:
                continue
            payload = raw.json()
            content = payload.get("content") if isinstance(payload, dict) else None
            if isinstance(content, str):
                import base64

                decoded = base64.b64decode(content).decode("utf-8", errors="replace")
                parts.append(f"# {path}\n{decoded}")
    text = "\n\n".join(parts).strip() or f"Repository {owner_repo}"
    return await _store(
        session,
        kind="repo",
        title=owner_repo,
        source=owner_repo,
        text=text,
        original=text.encode("utf-8"),
        filename="repo.txt",
    )


async def ingest_post(session: Session, post_id: str, text: str, title: str) -> KbDocument:
    return await _store(
        session,
        kind="post",
        title=title,
        source=post_id,
        text=text,
        original=text.encode("utf-8"),
        filename="post.txt",
    )


async def ingest_text(
    session: Session,
    *,
    title: str,
    text: str,
    kind: str = "file",
    source: str = "",
) -> KbDocument:
    return await _store(
        session,
        kind=kind,
        title=title,
        source=source or title,
        text=text,
        original=text.encode("utf-8"),
        filename="extracted.txt",
    )


async def _store(
    session: Session,
    *,
    kind: str,
    title: str,
    source: str,
    text: str,
    original: bytes | None,
    filename: str,
    doc_id: str | None = None,
    path: str | None = None,
) -> KbDocument:
    doc_id = doc_id or str(ULID())
    stored_path = path
    if original is not None:
        stored = _write_upload(doc_id, filename, original)
        (stored.parent / "extracted.txt").write_text(text, encoding="utf-8")
        stored_path = str(stored)
    row = KbDocument(
        id=doc_id,
        kind=kind,
        title=title,
        source=source,
        path=stored_path,
        meta={"chars": len(text)},
    )
    session.add(row)
    session.flush()
    chunks = chunk_document(text) or ([text] if text.strip() else [])
    vectors = await embed_chunks(chunks)
    for index, chunk in enumerate(chunks):
        session.add(
            KbChunk(
                id=str(ULID()),
                doc_id=doc_id,
                ord=index,
                text=chunk,
                embedding=vectors[index] if index < len(vectors) else keyword_embed(chunk),
            )
        )
    session.flush()
    return row


def extract_pdf_bytes(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
