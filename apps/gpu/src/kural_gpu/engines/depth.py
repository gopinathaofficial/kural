"""Depth engine: Depth Anything V2 Small (Apache-2.0). Writes a grayscale map, near = bright.

Run as::

    python -m kural_gpu.engines.depth --socket /tmp/depth.sock
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Kural depth engine", version="0.1.0")
MODEL_ID = os.environ.get("DEPTH_MODEL", "depth-anything/Depth-Anything-V2-Small-hf")
_PIPE: Any = None


class DepthBody(BaseModel):
    path: str = Field(min_length=1)
    out_path: str = Field(min_length=1)


def _resolve(path: str) -> Path:
    raw = Path(path)
    return raw if raw.is_absolute() else Path(os.environ.get("DATA_DIR", "/data")) / path


def normalize_depth(values: Any) -> Any:
    """Percentile-normalise to 0..255 uint8 so outliers do not flatten the map."""
    import numpy as np

    arr = np.asarray(values, dtype="float32")
    lo, hi = np.percentile(arr, [2, 98])
    scaled = np.clip((arr - lo) / max(float(hi - lo), 1e-6), 0, 1)
    return (scaled * 255).astype("uint8")


def _pipe() -> Any:
    global _PIPE
    if _PIPE is None:
        import torch
        from transformers import pipeline

        _PIPE = pipeline(
            "depth-estimation",
            model=MODEL_ID,
            device=0 if torch.cuda.is_available() else -1,
        )
    return _PIPE


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "engine": "depth", "model": MODEL_ID, "loaded": _PIPE is not None}


@app.post("/depth")
@app.post("/image/depth")
def depth(body: DepthBody) -> dict[str, Any]:
    from PIL import Image

    started = time.perf_counter()
    image = Image.open(_resolve(body.path)).convert("RGB")
    result = _pipe()(image)
    # `predicted_depth` is disparity (near = large); resize back to the source size.
    tensor = result["predicted_depth"].squeeze().float().cpu().numpy()
    gray = Image.fromarray(normalize_depth(tensor)).resize(image.size)
    out = _resolve(body.out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    gray.save(out)
    return {"out_path": str(out), "ms": int((time.perf_counter() - started) * 1000), "model": MODEL_ID}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kural_gpu.engines.depth")
    parser.add_argument("--socket", default="")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7011)
    args = parser.parse_args(argv)
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
