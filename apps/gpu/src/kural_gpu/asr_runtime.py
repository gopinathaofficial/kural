"""CUDA 11 / cuDNN 8 runtime paths for CTranslate2 4.4 ASR."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

ASR_REQUIRED_LIBS = (
    "libcudnn_ops_infer.so.8",
    "libcublasLt.so.11",
)
_NVIDIA_LIB_PARTS = (
    ("nvidia", "cudnn", "lib"),
    ("nvidia", "cublas", "lib"),
    ("nvidia", "cuda_runtime", "lib"),
)


def asr_library_dirs(venv: str | Path | None = None) -> list[str]:
    root = Path(venv or os.environ.get("ASR_VENV", "/venvs/asr"))
    found: list[str] = []
    lib_root = root / "lib"
    if not lib_root.is_dir():
        return found
    for site in sorted(lib_root.glob("python*/site-packages")):
        for parts in _NVIDIA_LIB_PARTS:
            candidate = site.joinpath(*parts)
            if candidate.is_dir():
                found.append(str(candidate))
    extra = os.environ.get("ASR_CUDA_LIBRARY_PATH", "")
    for item in extra.split(os.pathsep):
        if item and item not in found:
            found.append(item)
    return found


def apply_asr_library_path(env: dict[str, str], venv: str | Path | None = None) -> dict[str, str]:
    dirs = asr_library_dirs(venv)
    current = [part for part in env.get("LD_LIBRARY_PATH", "").split(os.pathsep) if part]
    merged: list[str] = []
    for item in [*dirs, *current]:
        if item not in merged:
            merged.append(item)
    if merged:
        env["LD_LIBRARY_PATH"] = os.pathsep.join(merged)
    return env


def _search_dirs(venv: str | Path | None = None) -> list[Path]:
    dirs = [Path(item) for item in asr_library_dirs(venv)]
    for item in os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep):
        if item:
            dirs.append(Path(item))
    dirs.extend(
        [
            Path("/usr/lib/x86_64-linux-gnu"),
            Path("/usr/local/cuda/lib64"),
            Path("/usr/local/cuda/lib"),
        ]
    )
    return dirs


def probe_asr_runtime(venv: str | Path | None = None) -> dict[str, Any]:
    root = Path(venv or os.environ.get("ASR_VENV", "/venvs/asr"))
    if not root.exists():
        return {
            "ok": None,
            "missing": [],
            "library_dirs": [],
            "detail": f"ASR venv not present at {root}",
        }
    missing: list[str] = []
    search = _search_dirs(root)
    for name in ASR_REQUIRED_LIBS:
        if not any((folder / name).is_file() for folder in search):
            missing.append(name)
    return {
        "ok": not missing,
        "missing": missing,
        "library_dirs": asr_library_dirs(root),
        "detail": "ok" if not missing else "missing " + ", ".join(missing),
    }
