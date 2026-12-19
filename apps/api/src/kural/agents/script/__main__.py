"""CLI: ``python -m kural.agents.script --report report.json``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kural.agents.research.state import Brief
from kural.agents.script.graph import run_script
from kural.config import get_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kural.agents.script")
    parser.add_argument("--report", required=True, help="Path to a research report JSON file")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.deepseek_api_key.get_secret_value().strip():
        print("SKIP: DEEPSEEK_API_KEY is empty; script CLI needs a live model.")
        return 0

    report_path = Path(args.report)
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    report, brief, sources = _unwrap(payload)
    state = run_script(report, brief=brief, sources=sources)
    out_dir = report_path.parent
    reel_path = out_dir / "reel.json"
    captions_path = out_dir / "captions.json"
    reel_path.write_text(json.dumps(state.get("reel") or {}, indent=2), encoding="utf-8")
    captions_path.write_text(json.dumps(state.get("captions") or {}, indent=2), encoding="utf-8")
    print(reel_path)
    print(captions_path)
    return 0


def _unwrap(payload: object) -> tuple[dict[str, object], Brief, list[dict[str, object]]]:
    if not isinstance(payload, dict):
        raise SystemExit("report JSON must be an object")
    report_raw = payload.get("report") if isinstance(payload.get("report"), dict) else payload
    if not isinstance(report_raw, dict):
        raise SystemExit("report JSON must contain a report object")
    brief_raw = payload.get("brief") if isinstance(payload.get("brief"), dict) else None
    topic = ""
    if isinstance(brief_raw, dict):
        topic = str(brief_raw.get("topic") or "")
    brief = Brief.model_validate(brief_raw or {"topic": topic or "untitled topic"})
    sources_raw = payload.get("sources")
    sources = sources_raw if isinstance(sources_raw, list) else []
    typed_sources = [item for item in sources if isinstance(item, dict)]
    return report_raw, brief, typed_sources


if __name__ == "__main__":
    raise SystemExit(main())
