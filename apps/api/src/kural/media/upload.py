"""Chunked media uploads with a 4 GB cap and resumable missing-chunk errors."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ulid import ULID

from kural.config import get_settings

CHUNK_SIZE = 8 * 1024 * 1024
MAX_BYTES = 4 * 1024 * 1024 * 1024


class UploadError(ValueError):
    def __init__(self, message: str, status: int = 400, missing: list[int] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.missing = missing or []


def _root() -> Path:
    path = Path(get_settings().data_dir) / "media" / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _dir(upload_id: str) -> Path:
    return _root() / upload_id


def _meta_path(upload_id: str) -> Path:
    return _dir(upload_id) / "meta.json"


def _read_meta(upload_id: str) -> dict[str, Any]:
    path = _meta_path(upload_id)
    if not path.is_file():
        raise UploadError("unknown upload", 404)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise UploadError("corrupt upload metadata", 500)
    return payload


def create_upload(filename: str, size: int, mime: str) -> dict[str, Any]:
    if size <= 0:
        raise UploadError("size must be positive")
    if size > MAX_BYTES:
        raise UploadError("file exceeds 4 GB limit", 413)
    upload_id = str(ULID())
    folder = _dir(upload_id)
    folder.mkdir(parents=True, exist_ok=True)
    chunks = (size + CHUNK_SIZE - 1) // CHUNK_SIZE
    meta = {
        "upload_id": upload_id,
        "filename": filename,
        "size": size,
        "mime": mime,
        "chunk_size": CHUNK_SIZE,
        "chunks": chunks,
        "received": [],
    }
    _meta_path(upload_id).write_text(json.dumps(meta), encoding="utf-8")
    return {"upload_id": upload_id, "chunk_size": CHUNK_SIZE}


def write_chunk(upload_id: str, index: int, data: bytes) -> dict[str, Any]:
    meta = _read_meta(upload_id)
    chunks = int(meta["chunks"])
    if index < 0 or index >= chunks:
        raise UploadError("chunk index out of range")
    expected = CHUNK_SIZE if index < chunks - 1 else int(meta["size"]) - CHUNK_SIZE * (chunks - 1)
    if len(data) > CHUNK_SIZE:
        raise UploadError("chunk exceeds 8 MB", 413)
    if index < chunks - 1 and len(data) != CHUNK_SIZE:
        raise UploadError(f"chunk {index} must be {CHUNK_SIZE} bytes")
    if index == chunks - 1 and len(data) != expected:
        raise UploadError(f"last chunk must be {expected} bytes")
    dest = _dir(upload_id) / f"{index:06d}.part"
    dest.write_bytes(data)
    received = set(int(item) for item in meta.get("received") or [])
    received.add(index)
    meta["received"] = sorted(received)
    _meta_path(upload_id).write_text(json.dumps(meta), encoding="utf-8")
    return {"upload_id": upload_id, "index": index, "received": meta["received"]}


def missing_chunks(upload_id: str) -> list[int]:
    meta = _read_meta(upload_id)
    received = set(int(item) for item in meta.get("received") or [])
    return [index for index in range(int(meta["chunks"])) if index not in received]


def assemble(upload_id: str, dest: Path) -> dict[str, Any]:
    meta = _read_meta(upload_id)
    missing = missing_chunks(upload_id)
    if missing:
        raise UploadError("missing chunks", 409, missing=missing)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as out:
        for index in range(int(meta["chunks"])):
            part = _dir(upload_id) / f"{index:06d}.part"
            out.write(part.read_bytes())
    if dest.stat().st_size != int(meta["size"]):
        dest.unlink(missing_ok=True)
        raise UploadError("assembled size mismatch", 400)
    shutil.rmtree(_dir(upload_id), ignore_errors=True)
    return meta
