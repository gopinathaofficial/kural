# ruff: noqa: E501
"""Turn an approved shot list into concrete files: portraits, stills, depth, mattes and clips.

Everything goes through the content-hash cache, so re-approving or re-rendering a reel never
regenerates an unchanged asset. Failures degrade a shot (clip -> still -> gradient) instead of
failing the render. Paths written into the reel are relative to the shared data dir.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Protocol

from kural.visuals import manim as manim_clips
from kural.visuals.assets.cache import AssetCache, content_key
from kural.visuals.assets.commons import fetch_portrait
from kural.visuals.assets.presets import build_prompt

log = logging.getLogger(__name__)

STILL_SIZE = (1080, 1920)
CLIP_SECONDS_CAP = 6.0


class Gpu(Protocol):
    async def generate_image(
        self, prompt: str, *, width: int, height: int, steps: int = 4,
        seed: int | None = None, style: str | None = None, out_path: str,
    ) -> dict[str, Any]: ...
    async def depth_map(self, *, path: str, out_path: str) -> dict[str, Any]: ...
    async def matte(self, *, path: str, out_path: str) -> dict[str, Any]: ...
    async def generate_video(
        self, *, engine: str, prompt: str, image_path: str, out_path: str,
        seed: int | None = None, seconds: float = 5.0,
    ) -> dict[str, Any]: ...


class Prepared:
    def __init__(self) -> None:
        self.keys: list[str] = []
        self.notes: list[str] = []
        self.gpu_calls: list[str] = []

    def note(self, scene: str, text: str) -> None:
        self.notes.append(f"{scene}: {text}")


def _rel(data_dir: Path, path: Path) -> str:
    return str(path.resolve().relative_to(Path(data_dir).resolve()))


async def _derive(
    cache: AssetCache, data_dir: Path, gpu: Gpu, key: str, kind: str, source: Path, prep: Prepared,
) -> str | None:
    entry = cache.get(key) or {}
    existing = (entry.get("derived") or {}).get(kind)
    if existing and (cache.root / existing).is_file():
        return _rel(data_dir, cache.root / existing)
    out = cache.path_for(f"{key}.{kind}", "png")
    try:
        call = gpu.depth_map if kind == "depth" else gpu.matte
        await call(path=str(source), out_path=str(out))
        prep.gpu_calls.append(kind)
    except Exception as exc:
        log.warning("derive %s failed: %s", kind, exc)
        return None
    if not out.is_file():
        return None
    cache.add_derived(key, kind, out.name)
    return _rel(data_dir, out)


async def _still(
    cache: AssetCache, data_dir: Path, gpu: Gpu, backdrop: dict[str, Any], preset: str | None,
    prep: Prepared,
) -> tuple[str, Path] | None:
    prompt = build_prompt(str(backdrop.get("prompt") or ""), preset)
    seed = backdrop.get("seed")
    key = content_key("still", prompt, seed, STILL_SIZE)
    cached = cache.get(key)
    if cached:
        path = cache.root / cached["file"]
    else:
        path = cache.path_for(key, "png")
        try:
            await gpu.generate_image(
                prompt, width=STILL_SIZE[0], height=STILL_SIZE[1], seed=seed, style=preset,
                out_path=str(path),
            )
            prep.gpu_calls.append("still")
        except Exception as exc:
            log.warning("still failed: %s", exc)
            return None
        if not path.is_file():
            return None
        cache.put(key, file=path.name, source="flux", prompt=prompt, seed=seed, license="generated")
    return key, path


async def _clip(
    cache: AssetCache, gpu: Gpu, backdrop: dict[str, Any], still: tuple[str, Path],
    seconds: float, prep: Prepared,
) -> tuple[str, Path] | None:
    engine = backdrop.get("engine") or "ltx"
    prompt = str(backdrop.get("prompt") or "")
    key = content_key("clip", engine, prompt, backdrop.get("seed"), still[0], round(seconds, 1))
    cached = cache.get(key)
    if cached:
        return key, cache.root / cached["file"]
    path = cache.path_for(key, "mp4")
    try:
        await gpu.generate_video(
            engine=engine, prompt=prompt, image_path=str(still[1]), out_path=str(path),
            seed=backdrop.get("seed"), seconds=min(seconds, CLIP_SECONDS_CAP),
        )
        prep.gpu_calls.append(f"clip:{engine}")
    except Exception as exc:
        log.warning("clip failed: %s", exc)
        return None
    if not path.is_file():
        return None
    cache.put(key, file=path.name, source=engine, prompt=prompt, license="generated")
    return key, path


async def _manim_backdrop(
    sid: str, duration: float, backdrop: dict[str, Any], cache: AssetCache, data_dir: Path, prep: Prepared,
) -> dict[str, Any]:
    name = str(backdrop.get("template") or "")
    params = dict(backdrop.get("params") or {})
    key = content_key("manim", name, params, round(duration, 1))
    cached = cache.get(key)
    path = cache.root / cached["file"] if cached else cache.path_for(key, "mp4")
    if not cached:
        ok = manim_clips.available() and await manim_clips.render_clip(name, params, path, duration)
        if not ok:
            prep.note(sid, "manim clip unavailable; using a gradient")
            return {"kind": "gradient", "grade": backdrop.get("grade") or "film"}
        cache.put(key, file=path.name, source="manim", prompt=name, license="generated")
    prep.keys.append(key)
    return {"kind": "clip", "src": _rel(data_dir, path), "grade": backdrop.get("grade")}


async def _prepare_motif(
    sid: str, duration: float, motif: dict[str, Any], cache: AssetCache, data_dir: Path, prep: Prepared,
) -> dict[str, Any] | None:
    """A ``clip`` motif with a Manim ``template`` becomes a cached card video; one with a ``src`` is kept.

    Returns None when the card cannot be produced, so the scene simply has no card."""
    if motif.get("kind") != "clip" or (motif.get("src") and not motif.get("template")):
        return motif
    name = str(motif.get("template") or "")
    params = {**(motif.get("params") or {}), "aspect": motif.get("aspect") or "4:3"}
    key = content_key("manim", name, params, round(duration, 1))
    cached = cache.get(key)
    path = cache.root / cached["file"] if cached else cache.path_for(key, "mp4")
    if not cached:
        ok = manim_clips.available() and await manim_clips.render_clip(name, params, path, duration)
        if not ok:
            prep.note(sid, "manim card unavailable; scene has no card")
            return None
        cache.put(key, file=path.name, source="manim", prompt=name, license="generated")
    prep.keys.append(key)
    out = {k: v for k, v in motif.items() if k not in {"template", "params"}}
    out["src"] = _rel(data_dir, path)
    return out


async def _prepare_backdrop(
    sid: str, duration: float, backdrop: dict[str, Any], *, cache: AssetCache, data_dir: Path,
    gpu: Gpu, http: Any | None, preset: str | None, prep: Prepared,
) -> dict[str, Any]:
    backdrop = dict(backdrop)
    kind = backdrop.get("kind")
    if kind == "manim":
        return await _manim_backdrop(sid, duration, backdrop, cache, data_dir, prep)
    if kind not in {"archive", "still", "clip"} or (backdrop.get("locked") and backdrop.get("src")):
        return backdrop
    source: tuple[str, Path] | None = None
    if kind == "archive":
        try:
            entry = await fetch_portrait(
                str(backdrop.get("query") or ""), cache, http, photo=backdrop.get("source") == "photo",
            )
        except Exception as exc:  # network down, Commons error: degrade, do not fail the render
            log.warning("archive lookup failed: %s", exc)
            entry = None
        if entry is None:
            prep.note(sid, "no openly licensed image found; using a gradient")
            backdrop["kind"] = "gradient"
        else:
            source = (entry["key"], cache.root / entry["file"])
            backdrop["credit"] = entry.get("credit")
    else:
        source = await _still(cache, data_dir, gpu, backdrop, preset, prep)
        if source is None:
            prep.note(sid, f"{kind} generation failed; using a gradient")
            backdrop["kind"] = "gradient"
    if source is not None:
        prep.keys.append(source[0])
        treatment = backdrop.get("treatment") or "kenBurns"
        backdrop["src"] = _rel(data_dir, source[1])
        if kind == "clip":
            clip = await _clip(cache, gpu, backdrop, source, duration, prep)
            if clip is None:
                prep.note(sid, "clip failed; using the still with parallax")
                backdrop["kind"] = "still"
                treatment = "parallax"
                backdrop["treatment"] = "parallax"
            else:
                prep.keys.append(clip[0])
                backdrop["poster"] = backdrop["src"]
                backdrop["src"] = _rel(data_dir, clip[1])
        if backdrop.get("kind") != "clip":
            if treatment == "parallax":
                depth = await _derive(cache, data_dir, gpu, source[0], "depth", source[1], prep)
                if depth:
                    backdrop["depth"] = depth
                else:
                    backdrop["treatment"] = "kenBurns"
                    prep.note(sid, "depth failed; using Ken Burns")
            elif treatment == "cutout":
                matte = await _derive(cache, data_dir, gpu, source[0], "matte", source[1], prep)
                if matte:
                    backdrop["matte"] = matte
                else:
                    backdrop["treatment"] = "kenBurns"
                    prep.note(sid, "matte failed; using Ken Burns")
    return {k: v for k, v in backdrop.items() if v is not None and k != "poster"}


async def prepare_visuals(
    reel: dict[str, Any], *, data_dir: Path, gpu: Gpu, http: Any | None = None,
    preset: str | None = None,
) -> tuple[dict[str, Any], Prepared]:
    """Return a copy of ``reel`` whose backdrops (scene and shot level) have concrete files."""
    cache = AssetCache(Path(data_dir) / "assets")
    prep = Prepared()
    out = dict(reel)
    scenes: list[dict[str, Any]] = []
    data = Path(data_dir)
    for scene in reel.get("scenes", []):
        scene = dict(scene)
        visual = scene.get("visual")
        if not visual:
            scenes.append(scene)
            continue
        sid = str(scene.get("id"))
        dur = float(scene.get("duration") or 12.0)  # narration length is unknown before TTS: hold generously
        kw: dict[str, Any] = {"cache": cache, "data_dir": data, "gpu": gpu, "http": http, "preset": preset, "prep": prep}
        new = dict(visual)
        if visual.get("backdrop"):
            new["backdrop"] = await _prepare_backdrop(sid, dur, visual["backdrop"], **kw)
        shots = []
        for i, shot in enumerate(visual.get("shots") or []):
            shot = dict(shot)
            if shot.get("backdrop"):
                shot["backdrop"] = await _prepare_backdrop(f"{sid}#{i + 1}", dur, shot["backdrop"], **kw)
            shots.append(shot)
        if shots:
            new["shots"] = shots
        if visual.get("motifs"):
            motifs = [await _prepare_motif(sid, dur, dict(m), cache, data, prep) for m in visual["motifs"]]
            new["motifs"] = [m for m in motifs if m]
        scene["visual"] = new
        scenes.append(scene)
    out["scenes"] = scenes
    prep.notes.extend(f"credit: {c}" for c in cache.credits(prep.keys))
    return out, prep
