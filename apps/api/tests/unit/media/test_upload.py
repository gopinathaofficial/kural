"""Chunk assembly, 4 GB limit, and resumable missing-chunk errors."""

from __future__ import annotations

from pathlib import Path

import pytest

from kural.config import get_settings
from kural.media.upload import (
    CHUNK_SIZE,
    MAX_BYTES,
    UploadError,
    assemble,
    create_upload,
    missing_chunks,
    write_chunk,
)


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_chunk_assembly(data_dir: Path) -> None:
    payload = b"a" * (CHUNK_SIZE + 123)
    created = create_upload("clip.mp4", len(payload), "video/mp4")
    upload_id = str(created["upload_id"])
    write_chunk(upload_id, 0, payload[:CHUNK_SIZE])
    write_chunk(upload_id, 1, payload[CHUNK_SIZE:])
    dest = data_dir / "out.bin"
    assemble(upload_id, dest)
    assert dest.read_bytes() == payload


def test_four_gb_limit(data_dir: Path) -> None:
    del data_dir
    with pytest.raises(UploadError) as exc:
        create_upload("huge.mp4", MAX_BYTES + 1, "video/mp4")
    assert exc.value.status == 413


def test_missing_chunk_is_resumable(data_dir: Path) -> None:
    payload = b"b" * (CHUNK_SIZE + 10)
    created = create_upload("clip.mp4", len(payload), "video/mp4")
    upload_id = str(created["upload_id"])
    write_chunk(upload_id, 0, payload[:CHUNK_SIZE])
    assert missing_chunks(upload_id) == [1]
    with pytest.raises(UploadError) as exc:
        assemble(upload_id, data_dir / "partial.bin")
    assert exc.value.status == 409
    assert exc.value.missing == [1]
    write_chunk(upload_id, 1, payload[CHUNK_SIZE:])
    dest = data_dir / "resumed.bin"
    assemble(upload_id, dest)
    assert dest.read_bytes() == payload
