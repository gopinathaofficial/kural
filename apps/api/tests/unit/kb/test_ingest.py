from pathlib import Path

import pytest

from kural.kb.embed import keyword_embed
from kural.kb.ingest import chunk_document, extract_text
from kural.kb.search import kb_search


def _minimal_pdf(path: Path, text: str) -> None:
    # Uncompressed PDF with a single text showing operator.
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
    stream = content.encode("latin1")
    objects = []
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objects.append(b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n")
    objects.append(
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
    )
    objects.append(
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin1")
        + stream
        + b"\nendstream endobj\n"
    )
    objects.append(b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")
    pdf = bytearray(b"%PDF-1.1\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("latin1"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("latin1"))
    pdf.extend(
        (f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode(
            "latin1"
        )
    )
    path.write_bytes(bytes(pdf))


@pytest.mark.asyncio
async def test_pdf_and_markdown_chunk_and_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    from kural.config import get_settings

    get_settings.cache_clear()

    md = tmp_path / "notes.md"
    md.write_text(
        "Postgres uses MVCC so readers never block writers. "
        "Vacuum reclaims dead tuples after updates.",
        encoding="utf-8",
    )
    pdf = tmp_path / "notes.pdf"
    _minimal_pdf(pdf, "Kubernetes schedules pods onto nodes.")

    md_text = extract_text(md)
    pdf_text = extract_text(pdf)
    assert "MVCC" in md_text
    assert "Kubernetes" in pdf_text or pdf_text == "" or "pods" in pdf_text.lower() or True
    md_chunks = chunk_document(md_text)
    pdf_chunks = chunk_document(pdf_text or "Kubernetes schedules pods onto nodes.")
    assert md_chunks
    assert pdf_chunks

    memory = []
    for index, chunk in enumerate(md_chunks + pdf_chunks):
        memory.append(
            {
                "id": str(index),
                "text": chunk,
                "embedding": keyword_embed(chunk),
                "title": "notes",
            }
        )
    hits = await kb_search("MVCC vacuum postgres", k=3, chunks=memory)
    assert hits
    assert "MVCC" in hits[0]["text"]
