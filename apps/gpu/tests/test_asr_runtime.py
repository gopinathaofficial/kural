from __future__ import annotations

from pathlib import Path

from kural_gpu.asr_runtime import apply_asr_library_path, asr_library_dirs, probe_asr_runtime
from kural_gpu.manager import EngineManager


def _touch_lib(root: Path, *parts: str) -> Path:
    path = root.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake")
    return path


def test_asr_library_dirs_find_cudnn8_and_cublas11(tmp_path: Path) -> None:
    site = tmp_path / "lib" / "python3.11" / "site-packages"
    cudnn = _touch_lib(site, "nvidia", "cudnn", "lib", "libcudnn_ops_infer.so.8")
    cublas = _touch_lib(site, "nvidia", "cublas", "lib", "libcublasLt.so.11")
    dirs = asr_library_dirs(tmp_path)
    assert str(cudnn.parent) in dirs
    assert str(cublas.parent) in dirs
    probed = probe_asr_runtime(tmp_path)
    assert probed["ok"] is True
    assert probed["missing"] == []


def test_probe_reports_missing_ctranslate_libraries(tmp_path: Path) -> None:
    (tmp_path / "lib" / "python3.11" / "site-packages").mkdir(parents=True)
    probed = probe_asr_runtime(tmp_path)
    assert probed["ok"] is False
    assert "libcudnn_ops_infer.so.8" in probed["missing"]
    assert "libcublasLt.so.11" in probed["missing"]


def test_manager_sets_asr_library_path_only_for_asr(tmp_path: Path, monkeypatch) -> None:
    site = tmp_path / "asr-venv" / "lib" / "python3.11" / "site-packages"
    cudnn_dir = site / "nvidia" / "cudnn" / "lib"
    cublas_dir = site / "nvidia" / "cublas" / "lib"
    cudnn_dir.mkdir(parents=True)
    cublas_dir.mkdir(parents=True)
    (cudnn_dir / "libcudnn_ops_infer.so.8").write_bytes(b"fake")
    (cublas_dir / "libcublasLt.so.11").write_bytes(b"fake")
    engines = {
        "asr": {
            "venv": str(tmp_path / "asr-venv"),
            "module": "kural_gpu.engines.asr",
            "gpu": True,
        },
        "embed": {
            "venv": str(tmp_path / "embed-venv"),
            "module": "kural_gpu.engines.embed",
            "gpu": False,
        },
    }
    manager = EngineManager(engines, socket_dir=str(tmp_path))
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/existing")
    asr_env = manager.engine_env("asr")
    embed_env = manager.engine_env("embed")
    assert str(cudnn_dir) in asr_env["LD_LIBRARY_PATH"].split(":")
    assert str(cublas_dir) in asr_env["LD_LIBRARY_PATH"].split(":")
    assert "/opt/existing" in asr_env["LD_LIBRARY_PATH"].split(":")
    assert str(cudnn_dir) not in embed_env.get("LD_LIBRARY_PATH", "").split(":")
    env = apply_asr_library_path({"LD_LIBRARY_PATH": "/opt/existing"}, tmp_path / "asr-venv")
    assert env["LD_LIBRARY_PATH"].startswith(str(cudnn_dir))


def test_asr_health_marks_crash_without_hiding_cuda(tmp_path: Path) -> None:
    engines = {
        "asr": {
            "venv": str(tmp_path / "missing-asr"),
            "module": "kural_gpu.engines.asr",
            "gpu": True,
        },
    }
    manager = EngineManager(engines, socket_dir=str(tmp_path))
    manager._engine_errors["asr"] = "Could not load library libcudnn_ops_infer.so.8"
    health = manager.asr_health()
    assert health["ok"] is False
    assert "libcudnn_ops_infer.so.8" in str(health["error"])
