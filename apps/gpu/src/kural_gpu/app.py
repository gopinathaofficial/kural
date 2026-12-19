"""GPU gateway. S0 exposes health and status only; engines land in later workstreams."""

from __future__ import annotations

import json
import subprocess
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Kural GPU", version="0.1.0")

_PROBE = """
import json
try:
    import torch
    cuda = bool(torch.cuda.is_available())
    device = torch.cuda.get_device_name(0) if cuda else ""
    vram = int(torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)) if cuda else 0
except Exception:
    cuda, device, vram = False, "", 0
print(json.dumps({"cuda": cuda, "device": device, "vram_total_mb": vram}))
"""


class HealthResponse(BaseModel):
    status: str
    cuda: bool
    device: str
    vram_total_mb: int


class StatusResponse(BaseModel):
    loaded: None = None
    queue: list[Any]


def _system_python() -> str:
    for candidate in ("/opt/conda/bin/python", "/usr/bin/python3", "python3"):
        try:
            subprocess.check_output(
                [candidate, "-c", "import torch"],
                timeout=10,
                stderr=subprocess.DEVNULL,
            )
            return candidate
        except Exception:
            continue
    return "/opt/conda/bin/python"


def probe_cuda() -> dict[str, Any]:
    try:
        raw = subprocess.check_output(
            [_system_python(), "-c", _PROBE],
            timeout=20,
            stderr=subprocess.DEVNULL,
        )
        payload = json.loads(raw.decode())
        if isinstance(payload, dict):
            return payload
    except Exception:
        pass
    return {"cuda": False, "device": "", "vram_total_mb": 0}


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    probed = probe_cuda()
    return HealthResponse(
        status="ok",
        cuda=bool(probed.get("cuda")),
        device=str(probed.get("device") or ""),
        vram_total_mb=int(probed.get("vram_total_mb") or 0),
    )


@app.get("/status", response_model=StatusResponse)
def status() -> StatusResponse:
    return StatusResponse(loaded=None, queue=[])
