"""CLI: ``python -m kural.agents.research "<topic>"`` writes ``runs/<id>/report.json``."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

from kural.agents.research.graph import run_research
from kural.config import get_settings


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        print('usage: python -m kural.agents.research "<topic>"')
        return 2
    settings = get_settings()
    if not settings.deepseek_api_key.get_secret_value().strip():
        print("SKIP: DEEPSEEK_API_KEY is empty; research CLI needs a live model.")
        return 0

    topic = args[0]
    run_id = uuid.uuid4().hex[:12]
    state = run_research(topic, run_id=run_id)
    out_dir = _runs_dir(run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.json"
    path.write_text(json.dumps(state.get("report") or {}, indent=2), encoding="utf-8")
    print(path)
    return 0


def _runs_dir(run_id: str) -> Path:
    data_dir = get_settings().data_dir
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        probe = data_dir / ".kural_write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        base = data_dir
    except OSError:
        base = Path("data")
    return base / "runs" / run_id


if __name__ == "__main__":
    raise SystemExit(main())
