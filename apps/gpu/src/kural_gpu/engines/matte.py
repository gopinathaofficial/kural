"""Matte engine: BiRefNet (MIT) subject cutout. Writes an RGBA PNG with the subject kept.

Run as::

    python -m kural_gpu.engines.matte --socket /tmp/matte.sock
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Kural matte engine", version="0.1.0")
MODEL_ID = os.environ.get("MATTE_MODEL", "ZhengPeng7/BiRefNet")
SIZE = 1024
_MODEL: Any = None


class MatteBody(BaseModel):
    path: str = Field(min_length=1)
    out_path: str = Field(min_length=1)


def _resolve(path: str) -> Path:
    raw = Path(path)
    return raw if raw.is_absolute() else Path(os.environ.get("DATA_DIR", "/data")) / path


def _model() -> Any:
    global _MODEL
    if _MODEL is None:
        import torch
        from transformers import AutoModelForImageSegmentation

        model = AutoModelForImageSegmentation.from_pretrained(MODEL_ID, trust_remote_code=True)
        model.eval()
        if torch.cuda.is_available():
            model = model.half().to("cuda")
        _MODEL = model
    return _MODEL


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "engine": "matte", "model": MODEL_ID, "loaded": _MODEL is not None}


@app.post("/matte")
@app.post("/image/matte")
def matte(body: MatteBody) -> dict[str, Any]:
    import torch
    from PIL import Image
    from torchvision import transforms

    started = time.perf_counter()
    image = Image.open(_resolve(body.path)).convert("RGB")
    prep = transforms.Compose(
        [
            transforms.Resize((SIZE, SIZE)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    model = _model()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tensor = prep(image).unsqueeze(0).to(device)
    if device == "cuda":
        tensor = tensor.half()
    with torch.no_grad():
        pred = model(tensor)[-1].sigmoid().float().cpu()[0].squeeze()
    mask = transforms.ToPILImage()(pred).resize(image.size)
    rgba = image.copy()
    rgba.putalpha(mask)
    out = _resolve(body.out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(out)
    return {"out_path": str(out), "ms": int((time.perf_counter() - started) * 1000), "model": MODEL_ID}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kural_gpu.engines.matte")
    parser.add_argument("--socket", default="")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7012)
    args = parser.parse_args(argv)
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
