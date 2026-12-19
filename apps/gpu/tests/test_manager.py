from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from kural_gpu.manager import EngineManager

FAKE_ENGINES = {
    "alpha": {
        "venv": "/venvs/missing-alpha",
        "module": "tests.fakes.echo_engine",
        "vram_mb": 6000,
        "gpu": True,
    },
    "beta": {
        "venv": "/venvs/missing-beta",
        "module": "tests.fakes.echo_engine",
        "vram_mb": 6000,
        "gpu": True,
    },
}


def _python(_name: str) -> str:
    return sys.executable


@pytest.fixture
def manager(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> EngineManager:
    root = Path(__file__).resolve().parents[1]
    monkeypatch.setenv("PYTHONPATH", str(root / "src") + ":" + str(root))
    return EngineManager(
        FAKE_ENGINES,
        vram_budget_mb=10500,
        idle_s=0.4,
        python_bin=_python,
        socket_dir=str(tmp_path),
    )


def test_second_engine_evicts_first(manager: EngineManager) -> None:
    async def run() -> None:
        await manager.ensure("alpha")
        running = {row["name"]: row["running"] for row in manager.status_engines()}
        assert running["alpha"] is True
        await manager.ensure("beta")
        status = {row["name"]: row for row in manager.status_engines()}
        assert status["alpha"]["running"] is False
        assert status["beta"]["running"] is True
        await manager.stop_all()

    asyncio.run(run())


def test_idle_reaper_stops_engine(manager: EngineManager) -> None:
    clock = {"now": 1000.0}
    manager.clock = lambda: clock["now"]

    async def run() -> None:
        await manager.ensure("alpha")
        clock["now"] = 1000.5
        await manager.reap_idle()
        status = {row["name"]: row for row in manager.status_engines()}
        assert status["alpha"]["running"] is False

    asyncio.run(run())
