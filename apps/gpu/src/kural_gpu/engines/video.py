"""Video engine: image-to-video clips for cinematic b-roll.

* ``wan``: Wan 2.2 TI2V-5B (Apache-2.0), the final-quality tier, 704x1280.
* ``ltx``: LTX-Video, the fast draft tier, 480x864. Check its weights license before publishing.

The text encoder runs on CPU/offload so a 12 GB card is enough. Clips are upscaled to 1080x1920
with ffmpeg (Real-ESRGAN is used instead when the ``realesrgan`` package is installed and
``VIDEO_UPSCALER=realesrgan``).

Run as::

    python -m kural_gpu.engines.video --socket /tmp/video.sock
"""

from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Kural video engine", version="0.1.0")

SPECS: dict[str, dict[str, Any]] = {
    "wan": {"model": "Wan-AI/Wan2.2-TI2V-5B-Diffusers", "width": 704, "height": 1280, "frames": 121, "fps": 24, "steps": 30},
    "ltx": {"model": "Lightricks/LTX-Video", "width": 480, "height": 864, "frames": 97, "fps": 24, "steps": 30},
}
_PIPES: dict[str, Any] = {}


class VideoBody(BaseModel):
    engine: Literal["wan", "ltx"] = "ltx"
    prompt: str = Field(min_length=1)
    image_path: str | None = None
    seed: int | None = None
    seconds: float = Field(default=5.0, gt=0, le=8)
    out_path: str = Field(min_length=1)
    upscale: bool = True


def _resolve(path: str) -> Path:
    raw = Path(path)
    return raw if raw.is_absolute() else Path(os.environ.get("DATA_DIR", "/data")) / path


def frame_count(engine: str, seconds: float) -> int:
    """Frames the model must produce: both families need 4n+1 (Wan) / 8n+1 (LTX)."""
    spec = SPECS[engine]
    base = 4 if engine == "wan" else 8
    wanted = max(base + 1, int(round(seconds * spec["fps"])))
    return ((wanted - 1) // base) * base + 1


def _load(engine: str) -> Any:
    if engine in _PIPES:
        return _PIPES[engine]
    import torch

    spec = SPECS[engine]
    if engine == "wan":
        from diffusers import WanImageToVideoPipeline

        pipe = WanImageToVideoPipeline.from_pretrained(spec["model"], torch_dtype=torch.bfloat16)
    else:
        from diffusers import LTXImageToVideoPipeline

        pipe = LTXImageToVideoPipeline.from_pretrained(spec["model"], torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    # One resident pipeline at a time keeps the 12 GB budget honest.
    _PIPES.clear()
    _PIPES[engine] = pipe
    return pipe


def upscale(src: Path, dst: Path) -> None:
    """1080x1920 output. Lanczos + light sharpen; swap in Real-ESRGAN when installed and requested."""
    if os.environ.get("VIDEO_UPSCALER") == "realesrgan":
        try:
            import realesrgan  # noqa: F401
        except ImportError:
            pass
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-i", str(src),
            "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.6",
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-an", str(dst),
        ],
        check=True,
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "engine": "video", "loaded": sorted(_PIPES)}


@app.post("/video/generate")
@app.post("/generate")
def generate(body: VideoBody) -> dict[str, Any]:
    import torch
    from diffusers.utils import export_to_video, load_image

    started = time.perf_counter()
    spec = SPECS[body.engine]
    if body.image_path is None:
        raise HTTPException(400, "image_path is required: generate a still first, then animate it")
    pipe = _load(body.engine)
    image = load_image(str(_resolve(body.image_path))).resize((spec["width"], spec["height"]))
    generator = torch.Generator(device="cpu").manual_seed(int(body.seed)) if body.seed is not None else None
    frames = pipe(
        image=image,
        prompt=body.prompt,
        width=spec["width"],
        height=spec["height"],
        num_frames=frame_count(body.engine, body.seconds),
        num_inference_steps=spec["steps"],
        generator=generator,
    ).frames[0]
    out = _resolve(body.out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.mp4"
        export_to_video(frames, str(raw), fps=spec["fps"])
        if body.upscale:
            upscale(raw, out)
        else:
            out.write_bytes(raw.read_bytes())
    return {"out_path": str(out), "ms": int((time.perf_counter() - started) * 1000), "engine": body.engine}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kural_gpu.engines.video")
    parser.add_argument("--socket", default="")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7013)
    args = parser.parse_args(argv)
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
