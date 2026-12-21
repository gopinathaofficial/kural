"""Engine lifecycle and VRAM budget. Killing a process is how CUDA memory is freed."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from kural_gpu.asr_runtime import apply_asr_library_path, probe_asr_runtime

VRAM_BUDGET_MB = int(os.environ.get("VRAM_BUDGET_MB", "10500"))
ENGINE_IDLE_S = float(os.environ.get("ENGINE_IDLE_S", "300"))
HEALTH_TIMEOUT_S = float(os.environ.get("ENGINE_HEALTH_TIMEOUT_S", "180"))

ENGINES: dict[str, dict[str, Any]] = {
    "voice": {
        "venv": "/venvs/voice",
        "module": "kural_gpu.engines.voice",
        "vram_mb": 6000,
        "gpu": True,
    },
    "embed": {
        "venv": "/venvs/embed",
        "module": "kural_gpu.engines.embed",
        "vram_mb": 200,
        "gpu": False,
    },
    "asr": {
        "venv": "/venvs/asr",
        "module": "kural_gpu.engines.asr",
        "vram_mb": 4000,
        "gpu": True,
    },
    "vision": {
        "venv": "/venvs/vision",
        "module": "kural_gpu.engines.vision",
        "vram_mb": 0,
        "gpu": False,
    },
    "image": {
        "venv": "/venvs/image",
        "module": "kural_gpu.engines.image",
        "vram_mb": 8000,
        "gpu": True,
    },
    "depth": {
        "venv": "/venvs/visual",
        "module": "kural_gpu.engines.depth",
        "vram_mb": 1500,
        "gpu": True,
    },
    "matte": {
        "venv": "/venvs/visual",
        "module": "kural_gpu.engines.matte",
        "vram_mb": 3000,
        "gpu": True,
    },
    "video": {
        "venv": "/venvs/video",
        "module": "kural_gpu.engines.video",
        "vram_mb": 10000,
        "gpu": True,
    },
}


class EngineManager:
    ENGINES = ENGINES

    def __init__(
        self,
        engines: dict[str, dict[str, Any]] | None = None,
        *,
        vram_budget_mb: int | None = None,
        idle_s: float | None = None,
        clock: Callable[[], float] | None = None,
        python_bin: Callable[[str], str] | None = None,
        socket_dir: str = "/tmp",
    ) -> None:
        self.engines = engines or dict(self.ENGINES)
        self.vram_budget_mb = VRAM_BUDGET_MB if vram_budget_mb is None else vram_budget_mb
        self.idle_s = ENGINE_IDLE_S if idle_s is None else idle_s
        self.clock = clock or time.monotonic
        self.python_bin = python_bin or self._default_python
        self.socket_dir = socket_dir
        self._procs: dict[str, asyncio.subprocess.Process] = {}
        self._last_used: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {name: asyncio.Lock() for name in self.engines}
        self._reaper: asyncio.Task[None] | None = None
        self._engine_errors: dict[str, str] = {}
        self._log_handles: dict[str, Any] = {}

    def _default_python(self, name: str) -> str:
        spec = self.engines[name]
        candidate = Path(str(spec["venv"])) / "bin" / "python"
        if candidate.is_file():
            return str(candidate)
        return sys.executable

    def socket_path(self, name: str) -> str:
        return str(Path(self.socket_dir) / f"{name}.sock")

    def start_reaper(self) -> None:
        if self._reaper is None or self._reaper.done():
            self._reaper = asyncio.create_task(self.idle_reaper(), name="engine-reaper")

    async def stop_reaper(self) -> None:
        if self._reaper is not None:
            self._reaper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reaper
            self._reaper = None

    def _running_gpu_vram(self, exclude: str | None = None) -> int:
        total = 0
        for name, proc in self._procs.items():
            if exclude and name == exclude:
                continue
            if proc.returncode is not None:
                continue
            spec = self.engines.get(name) or {}
            if spec.get("gpu"):
                total += int(spec.get("vram_mb") or 0)
        return total

    def _lru_gpu(self, exclude: str) -> str | None:
        candidates: list[tuple[float, str]] = []
        for name, proc in self._procs.items():
            if name == exclude or proc.returncode is not None:
                continue
            spec = self.engines.get(name) or {}
            if spec.get("gpu"):
                candidates.append((self._last_used.get(name, 0.0), name))
        if not candidates:
            return None
        candidates.sort()
        return candidates[0][1]

    async def stop(self, name: str) -> None:
        proc = self._procs.get(name)
        if proc is None:
            return
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.send_signal(signal.SIGTERM)
            try:
                await asyncio.wait_for(proc.wait(), timeout=10)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
        self._procs.pop(name, None)
        handle = self._log_handles.pop(name, None)
        if handle is not None:
            with contextlib.suppress(Exception):
                handle.close()
        sock = Path(self.socket_path(name))
        if sock.exists():
            sock.unlink(missing_ok=True)

    async def stop_all(self) -> None:
        for name in list(self._procs):
            await self.stop(name)

    async def _wait_health(self, name: str) -> None:
        sock = self.socket_path(name)
        deadline = self.clock() + HEALTH_TIMEOUT_S
        last_error = "engine did not become healthy"
        while self.clock() < deadline:
            proc = self._procs.get(name)
            if proc is not None and proc.returncode is not None:
                raise RuntimeError(f"engine {name} exited with {proc.returncode}")
            if Path(sock).exists():
                try:
                    transport = httpx.AsyncHTTPTransport(uds=sock)
                    async with httpx.AsyncClient(transport=transport, timeout=2.0) as client:
                        resp = await client.get("http://engine/health")
                        if resp.status_code == 200:
                            return
                        last_error = f"health status {resp.status_code}"
                except Exception as exc:
                    last_error = str(exc)
            await asyncio.sleep(0.1)
        raise TimeoutError(f"engine {name} health timeout: {last_error}")

    async def ensure(self, name: str) -> None:
        if name not in self.engines:
            raise KeyError(f"unknown engine {name}")
        lock = self._locks.setdefault(name, asyncio.Lock())
        async with lock:
            proc = self._procs.get(name)
            alive = proc is not None and proc.returncode is None
            if alive and Path(self.socket_path(name)).exists():
                self._last_used[name] = self.clock()
                return
            spec = self.engines[name]
            if spec.get("gpu"):
                needed = int(spec.get("vram_mb") or 0)
                while self._running_gpu_vram(exclude=name) + needed > self.vram_budget_mb:
                    victim = self._lru_gpu(exclude=name)
                    if victim is None:
                        break
                    await self.stop(victim)
            sock = self.socket_path(name)
            Path(sock).unlink(missing_ok=True)
            env = self.engine_env(name)
            log_path = Path(self.socket_dir) / f"{name}.engine.log"
            log_handle = log_path.open("ab")
            self._log_handles[name] = log_handle
            proc = await asyncio.create_subprocess_exec(
                self.python_bin(name),
                "-m",
                str(spec["module"]),
                "--socket",
                sock,
                stdout=log_handle,
                stderr=log_handle,
                env=env,
            )
            self._procs[name] = proc
            try:
                await self._wait_health(name)
            except Exception as exc:
                self._engine_errors[name] = str(exc)
                await self.stop(name)
                raise
            self._engine_errors.pop(name, None)
            self._last_used[name] = self.clock()

    def engine_env(self, name: str) -> dict[str, str]:
        env = os.environ.copy()
        src_root = str(Path(__file__).resolve().parents[1])
        env["PYTHONPATH"] = os.pathsep.join(
            [p for p in [env.get("PYTHONPATH", ""), src_root] if p]
        )
        spec = self.engines.get(name) or {}
        if name == "asr":
            apply_asr_library_path(env, spec.get("venv"))
        return env

    def asr_health(self) -> dict[str, Any]:
        spec = self.engines.get("asr") or {}
        runtime = probe_asr_runtime(spec.get("venv"))
        proc = self._procs.get("asr")
        crashed = proc is not None and proc.returncode not in (None, 0)
        last_error = self._engine_errors.get("asr")
        if crashed and not last_error:
            last_error = f"ASR engine exited with {proc.returncode if proc is not None else '?'}"
        runtime_ok = runtime.get("ok")
        ok: bool | None
        if runtime_ok is False or last_error or crashed:
            ok = False
        elif runtime_ok is True:
            ok = True
        else:
            ok = None
        detail = last_error or str(runtime.get("detail") or "")
        return {
            "ok": ok,
            "cuda_runtime": runtime,
            "error": last_error,
            "detail": detail,
            "running": proc is not None and proc.returncode is None,
        }

    async def call(
        self,
        name: str,
        path: str,
        json: dict[str, Any] | None = None,
        files: Any = None,
        timeout_s: float = 600.0,
    ) -> dict[str, Any]:
        try:
            await self.ensure(name)
            sock = self.socket_path(name)
            transport = httpx.AsyncHTTPTransport(uds=sock)
            async with httpx.AsyncClient(transport=transport, timeout=timeout_s) as client:
                if files is not None:
                    resp = await client.post(f"http://engine{path}", data=json, files=files)
                elif json is None:
                    resp = await client.get(f"http://engine{path}")
                else:
                    resp = await client.post(f"http://engine{path}", json=json)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            self._engine_errors[name] = str(exc)
            proc = self._procs.get(name)
            if proc is not None and proc.returncode not in (None, 0):
                self._engine_errors[name] = (
                    f"{exc}; engine exited with {proc.returncode}"
                )
            raise
        self._engine_errors.pop(name, None)
        self._last_used[name] = self.clock()
        return payload if isinstance(payload, dict) else {"result": payload}

    async def idle_reaper(self) -> None:
        while True:
            await asyncio.sleep(min(5.0, max(0.2, self.idle_s / 4)))
            await self.reap_idle()

    async def reap_idle(self) -> None:
        now = self.clock()
        for name in list(self._procs):
            last = self._last_used.get(name, 0.0)
            if now - last >= self.idle_s:
                spec = self.engines.get(name) or {}
                if spec.get("gpu") or True:
                    await self.stop(name)

    def status_engines(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name, spec in self.engines.items():
            proc = self._procs.get(name)
            running = proc is not None and proc.returncode is None
            rows.append(
                {
                    "name": name,
                    "running": running,
                    "pid": proc.pid if running and proc is not None else None,
                    "vram_mb_est": int(spec.get("vram_mb") or 0) if running else 0,
                    "last_used": self._last_used.get(name),
                }
            )
        return rows
