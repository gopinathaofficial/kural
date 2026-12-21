# ruff: noqa: E501
"""Content-hash asset cache with a manifest recording source, license, prompt, seed and derived files."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def content_key(*parts: object) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class AssetCache:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "manifest.json"

    def _load(self) -> dict[str, Any]:
        if not self.manifest_path.is_file():
            return {}
        data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}

    def path_for(self, key: str, ext: str) -> Path:
        return self.root / f"{key}.{ext.lstrip('.')}"

    def get(self, key: str) -> dict[str, Any] | None:
        entry = self._load().get(key)
        if not isinstance(entry, dict):
            return None
        files = [entry.get("file"), *(entry.get("derived") or {}).values()]
        if any(f and not (self.root / str(f)).is_file() for f in files):
            return None
        return entry

    def put(self, key: str, **entry: Any) -> dict[str, Any]:
        manifest = self._load()
        merged = {**(manifest.get(key) or {}), **entry}
        manifest[key] = merged
        tmp = self.manifest_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.manifest_path)
        return merged

    def add_derived(self, key: str, kind: str, filename: str) -> None:
        entry = self._load().get(key) or {}
        derived = dict(entry.get("derived") or {})
        derived[kind] = filename
        self.put(key, derived=derived)

    def credits(self, keys: list[str]) -> list[str]:
        """Attribution lines for every cached asset that needs credit."""
        manifest = self._load()
        lines: list[str] = []
        for key in keys:
            credit = (manifest.get(key) or {}).get("credit")
            if credit and credit not in lines:
                lines.append(str(credit))
        return lines

    def missing_license(self, keys: list[str]) -> list[str]:
        manifest = self._load()
        return [k for k in keys if not (manifest.get(k) or {}).get("license")]
