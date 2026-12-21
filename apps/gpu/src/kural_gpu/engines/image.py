"""Image engine server: FLUX.1-schnell NF4 with SDXL-Turbo fallback.

Run as::

    python -m kural_gpu.engines.image --socket /tmp/image.sock
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Kural image engine", version="0.1.0")

_PIPE: Any = None
_BACKEND = "unloaded"
STYLE_SUFFIX = (
    "clean flat tech illustration, isometric, soft gradients, "
    "no text, high contrast, minimal"
)
STYLES = {
    "flat_tech": STYLE_SUFFIX,
    "cinematic": (
        "cinematic film still, shallow depth of field, volumetric light, anamorphic bokeh, "
        "dramatic color grade, 35mm grain, no text"
    ),
    "engraving": "antique steel engraving, cross-hatching, aged paper texture, museum archive plate, no text",
    "macro": "macro photography, extreme close-up, crisp detail, soft studio rim light, dark background, no text",
    "dusk_landscape": "wide dusk landscape, long shadows, purple and orange sky, atmospheric haze, epic scale, no text",
}


class GenerateBody(BaseModel):
    prompt: str
    negative: str | None = None
    width: int = 1024
    height: int = 1024
    steps: int = 4
    seed: int | None = None
    style: str | None = None
    out_path: str = Field(min_length=1)


class GenerateResponse(BaseModel):
    out_path: str
    ms: int
    backend: str


def _resolve_out(path: str) -> Path:
    raw = Path(path)
    if raw.is_absolute():
        return raw
    data = Path(os.environ.get("DATA_DIR", "/data"))
    return data / path


def load_pipeline() -> tuple[Any, str]:
    global _PIPE, _BACKEND
    if _PIPE is not None:
        return _PIPE, _BACKEND
    try:
        _PIPE = _load_flux()
        _BACKEND = "flux-schnell-nf4"
        return _PIPE, _BACKEND
    except Exception as flux_exc:
        try:
            _PIPE = _load_sdxl_turbo()
            _BACKEND = "sdxl-turbo"
            return _PIPE, _BACKEND
        except Exception as turbo_exc:
            raise RuntimeError(
                f"FLUX load failed ({flux_exc}); SDXL-Turbo fallback failed ({turbo_exc})"
            ) from turbo_exc


def _load_flux() -> Any:
    import torch
    from diffusers import BitsAndBytesConfig, FluxPipeline

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    pipe = FluxPipeline.from_pretrained(
        "black-forest-labs/FLUX.1-schnell",
        torch_dtype=torch.bfloat16,
        transformer_quantization_config=quant,
    )
    pipe.enable_model_cpu_offload()
    return pipe


def _load_sdxl_turbo() -> Any:
    import torch
    from diffusers import AutoPipelineForText2Image

    pipe = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sdxl-turbo",
        torch_dtype=torch.float16,
        variant="fp16",
    )
    pipe.to("cuda")
    return pipe


def generate_image(body: GenerateBody) -> GenerateResponse:
    started = time.perf_counter()
    pipe, backend = load_pipeline()
    prompt = body.prompt.strip()
    if body.style and body.style in STYLES:
        prompt = f"{prompt}, {STYLES[body.style]}"
    elif "no text" not in prompt.lower():
        prompt = f"{prompt}, {STYLE_SUFFIX}"
    width = body.width
    height = body.height
    steps = body.steps
    generator = None
    if body.seed is not None:
        import torch

        generator = torch.Generator(device="cuda").manual_seed(int(body.seed))
    if backend == "sdxl-turbo":
        width = 512
        height = 512
        steps = 1
        image = pipe(
            prompt=prompt,
            num_inference_steps=steps,
            guidance_scale=0.0,
            width=width,
            height=height,
            generator=generator,
        ).images[0]
        image = image.resize((body.width, body.height))
    else:
        image = pipe(
            prompt=prompt,
            num_inference_steps=max(1, steps or 4),
            guidance_scale=0.0,
            width=width,
            height=height,
            generator=generator,
            max_sequence_length=256,
        ).images[0]
    out = _resolve_out(body.out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    ms = int((time.perf_counter() - started) * 1000)
    return GenerateResponse(out_path=str(out), ms=ms, backend=backend)


@app.get("/health")
def health() -> dict[str, Any]:
    cuda = False
    device = ""
    try:
        import torch

        cuda = bool(torch.cuda.is_available())
        device = torch.cuda.get_device_name(0) if cuda else ""
    except Exception:
        pass
    return {"status": "ok", "cuda": cuda, "device": device, "backend": _BACKEND}


@app.post("/image/generate", response_model=GenerateResponse)
@app.post("/generate", response_model=GenerateResponse)
def generate(body: GenerateBody) -> GenerateResponse:
    return generate_image(body)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kural_gpu.engines.image")
    parser.add_argument("--socket", default="")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7010)
    args = parser.parse_args(argv)
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
