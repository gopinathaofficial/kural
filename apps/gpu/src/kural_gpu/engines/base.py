"""Engine server helpers: FastAPI over a unix socket plus shared path resolution."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))


def resolve_data_path(path: str, *, must_exist: bool = True) -> Path:
    candidate = Path(path)
    if candidate.is_file() or (not must_exist and candidate.is_absolute()):
        return candidate
    rooted = DATA_DIR / path
    if rooted.is_file() or not must_exist:
        return rooted
    if candidate.is_absolute():
        if must_exist and not candidate.exists():
            raise HTTPException(404, f"path not found: {path}")
        return candidate
    if must_exist:
        raise HTTPException(404, f"path not found: {path}")
    return rooted


def serve(app: FastAPI, default_port: int) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", default="")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host="127.0.0.1", port=args.port or default_port, log_level="info")
