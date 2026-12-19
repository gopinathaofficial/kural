"""Export ReelDoc JSON Schema: ``python -m kural.reel.export_schema``."""

from __future__ import annotations

import json
from pathlib import Path

from kural.assets.schema import assets_json_schema
from kural.reel.schema import ReelDoc


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "apps" / "renderer").is_dir() and (parent / "Makefile").is_file():
            return parent
    raise FileNotFoundError("could not find the Kural repo root")


def schema_path() -> Path:
    return repo_root() / "apps" / "renderer" / "schema" / "reel.schema.json"


def assets_schema_path() -> Path:
    return repo_root() / "apps" / "renderer" / "schema" / "assets.schema.json"


def export_schema(path: Path | None = None) -> Path:
    target = path or schema_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = ReelDoc.model_json_schema()
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def export_assets_schema(path: Path | None = None) -> Path:
    target = path or assets_schema_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(assets_json_schema(), indent=2) + "\n", encoding="utf-8")
    return target


def main() -> int:
    written = export_schema()
    assets = export_assets_schema()
    print(written)
    print(assets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
