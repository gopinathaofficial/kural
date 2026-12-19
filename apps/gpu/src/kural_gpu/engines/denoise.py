"""DeepFilterNet3 denoise helpers (voice venv)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

_DF: tuple[Any, Any, Any] | None = None


def _model() -> tuple[Any, Any, Any]:
    global _DF
    if _DF is not None:
        return _DF
    from df.enhance import init_df

    _DF = init_df()
    return _DF


def estimate_snr(path: Path) -> float:
    import numpy as np
    import soundfile as sf

    audio, _sr = sf.read(str(path), always_2d=False)
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if samples.size == 0:
        return 0.0
    frame = 1024
    hop = 512
    energies: list[float] = []
    for start in range(0, max(1, samples.size - frame), hop):
        chunk = samples[start : start + frame]
        energies.append(float(np.sqrt(np.mean(chunk * chunk) + 1e-12)))
    if not energies:
        return 0.0
    arr = np.asarray(energies)
    speech = arr[arr >= np.percentile(arr, 80)]
    noise = arr[arr <= np.percentile(arr, 20)]
    rms_s = float(np.mean(speech)) if speech.size else 0.0
    rms_n = float(np.mean(noise)) if noise.size else 1e-12
    return float(20.0 * np.log10((rms_s + 1e-12) / (rms_n + 1e-12)))


def denoise_file(in_path: Path, out_path: Path) -> tuple[float, float]:
    from df.enhance import enhance, load_audio, save_audio

    snr_before = estimate_snr(in_path)
    model, df_state, _ = _model()
    audio, _ = load_audio(str(in_path), sr=df_state.sr())
    enhanced = enhance(model, df_state, audio)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_audio(str(out_path), enhanced, df_state.sr())
    snr_after = estimate_snr(out_path)
    return snr_before, snr_after
