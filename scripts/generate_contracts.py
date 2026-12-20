"""Export FastAPI OpenAPI and generate TypeScript contracts for the web client."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
WEB = ROOT / "apps" / "web"
OPENAPI = WEB / "src" / "api" / "openapi.json"
GENERATED = WEB / "src" / "api" / "generated.ts"


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _ts(schema: dict[str, Any] | None, schemas: dict[str, Any]) -> str:
    if not schema:
        return "unknown"
    if "$ref" in schema:
        return _ref_name(str(schema["$ref"]))
    if "anyOf" in schema or "oneOf" in schema:
        parts = [_ts(item, schemas) for item in schema.get("anyOf") or schema.get("oneOf") or []]
        return " | ".join(dict.fromkeys(parts)) or "unknown"
    if "allOf" in schema:
        parts = [_ts(item, schemas) for item in schema["allOf"]]
        return " & ".join(parts) or "unknown"
    if "enum" in schema:
        values = []
        for item in schema["enum"]:
            values.append(json.dumps(item))
        return " | ".join(values) or "unknown"
    kind = schema.get("type")
    if isinstance(kind, list):
        return " | ".join(_ts({**schema, "type": item}, schemas) for item in kind)
    if kind == "array":
        return f"Array<{_ts(schema.get('items') or {}, schemas)}>"
    if kind == "object" or "properties" in schema or "additionalProperties" in schema:
        props = schema.get("properties") or {}
        required = set(schema.get("required") or [])
        additional = schema.get("additionalProperties")
        if not props and additional is True:
            return "Record<string, unknown>"
        if not props and isinstance(additional, dict):
            return f"Record<string, {_ts(additional, schemas)}>"
        fields = []
        for name, prop in props.items():
            optional = "" if name in required else "?"
            fields.append(f"  {json.dumps(name)}{optional}: {_ts(prop, schemas)};")
        if not props and additional is True:
            return "Record<string, unknown>"
        body = "\n".join(fields)
        return "{\n" + body + "\n}" if fields else "Record<string, unknown>"
    return {
        "string": "string",
        "integer": "number",
        "number": "number",
        "boolean": "boolean",
        "null": "null",
    }.get(str(kind), "unknown")


def render(spec: dict[str, Any]) -> str:
    schemas = spec.get("components", {}).get("schemas", {})
    lines = [
        "/* Generated from the Kural FastAPI OpenAPI document. Do not edit. */",
        "",
    ]
    for name in sorted(schemas):
        lines.append(f"export type {name} = {_ts(schemas[name], schemas)};")
        lines.append("")
    lines.append("export type Schemas = {")
    for name in sorted(schemas):
        lines.append(f"  {name}: {name};")
    lines.append("};")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    sys.path.insert(0, str(API / "src"))
    from kural.main import create_app

    spec = create_app().openapi()
    OPENAPI.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    GENERATED.write_text(render(spec), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
