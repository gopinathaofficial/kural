"""Load recorded connector JSON when KURAL_FAKE_SOCIAL=1."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from kural.connectors.base import SourceDoc

_FIXTURE_ROOTS = (
    Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "connectors",
    Path("/app/tests/fixtures/connectors"),
)


def fixture_dir(source_type: str) -> Path | None:
    for root in _FIXTURE_ROOTS:
        candidate = root / source_type
        if candidate.is_dir():
            return candidate
    return None


def load_fixture_docs(source_type: str, *, kind: str = "search") -> list[SourceDoc]:
    folder = fixture_dir(source_type)
    if folder is None:
        return []
    preferred = folder / f"{kind}.json"
    paths = [preferred] if preferred.is_file() else sorted(folder.glob("*.json"))
    docs: list[SourceDoc] = []
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = (
            payload
            if isinstance(payload, list)
            else payload.get("docs") or payload.get("items") or []
        )
        if isinstance(payload, dict) and not rows and "source_type" in payload:
            rows = [payload]
        for row in rows:
            if not isinstance(row, dict):
                continue
            data = dict(row)
            data.setdefault("source_type", source_type)
            published = data.get("published_at")
            if isinstance(published, str) and published:
                data["published_at"] = datetime.fromisoformat(published.replace("Z", "+00:00"))
            docs.append(SourceDoc.model_validate(data))
    return docs


def load_raw_fixture(source_type: str, name: str) -> Any:
    folder = fixture_dir(source_type)
    if folder is None:
        raise FileNotFoundError(f"no fixtures for {source_type}")
    path = folder / name
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return text
