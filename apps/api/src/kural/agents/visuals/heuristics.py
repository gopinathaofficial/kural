# ruff: noqa: E501
"""Deterministic shot planning rules. Used as the LLM fallback and as the safety net after it."""

from __future__ import annotations

import re
from typing import Any

from kural.agents.visuals.schemas import SceneBeat, VisualBudget
from kural.reel.schema import SceneVisual

KIT_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("terrain", ("downhill", "slope", "valley", "hill", "descent", "minimum", "gradient", "loss")),
    ("network", ("backprop", "backward", "neural", "layer", "forward", "neuron")),
    ("field", ("billion", "million", "millions", "trillion", "scale", "knobs", "parameters")),
    ("corridor", ("timeline", "sequence", "primes", "history", "years", "centuries")),
    ("stack", ("stack", "system", "architecture", "layers", "pipeline")),
]
INFO_DENSE_TYPES = {"code", "codeDiff", "table", "terminal", "diagram", "quiz", "complexity", "comparison"}
YEAR = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b")
TRANSITIONS = ["lightLeak", "whip", "flash", "filmBurn"]


def norm_word(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum() or ch == "'").lower()


def pick_kit(text: str) -> str | None:
    words = {norm_word(w) for w in text.split()}
    for kit, keys in KIT_KEYWORDS:
        if words & set(keys):
            return kit
    return None


def first_anchor(narration: str, candidates: list[str]) -> str | None:
    """A ``word:`` anchor for the first candidate that is really spoken in the scene."""
    spoken = {norm_word(w): w for w in narration.split()}
    for cand in candidates:
        for token in cand.split():
            key = norm_word(token)
            if key and key in spoken:
                return f"word:{key}"
    return None


def mid_anchor(narration: str) -> str | None:
    """Anchor on a distinctive word near the middle of the narration: a natural place for a cut."""
    words = narration.split()
    if len(words) < 14:
        return None
    keys = [norm_word(w) for w in words]
    mid = len(words) // 2
    for off in sorted(range(-len(words) // 4, len(words) // 4 + 1), key=abs):
        i = mid + off
        if 0 <= i < len(keys) and len(keys[i]) > 3 and keys.count(keys[i]) == 1:
            return f"word:{keys[i]}"
    return None


BIG_NUMBER = re.compile(r"\b(\d[\d,.]*)\s*(thousand|million|billion|trillion|percent|%|k|m|b)?\b", re.I)
SUFFIX = {"thousand": "K", "million": "M", "billion": "B", "trillion": "T", "percent": "%", "%": "%", "k": "K", "m": "M", "b": "B"}


def pick_graphics(narration: str) -> list[dict[str, Any]]:
    """Meaningful mini graphics for what is being said: a descent curve, sliders, bars or a counting number."""
    words = [norm_word(w) for w in narration.split()]
    out: list[dict[str, Any]] = []

    def first(*cands: str) -> str | None:
        return next((c for c in cands if c in words), None)

    number = next(
        (m for m in BIG_NUMBER.finditer(narration) if m.group(2) and not YEAR.fullmatch(m.group(1))), None
    )
    if number:
        value = number.group(1).replace(",", "") + SUFFIX[number.group(2).lower()]
        anchor = first(norm_word(number.group(2)), "billion", "million") or first(*words[:1])
        label = "parameters" if first("knobs", "parameters", "weights") else None
        out.append({"kind": "counter", "value": value, "label": label, "at": f"word:{anchor}" if anchor else 0.4, "dur": 3.2})
        return out
    big = first("big", "large", "huge", "leap", "explodes", "overshoot")
    small = first("small", "tiny", "slow", "never")
    if big and small:
        out.append({"kind": "curve", "value": "1.3", "at": f"word:{big}", "dur": 2.8})
        out.append({"kind": "curve", "value": "0.08", "at": f"word:{small}", "dur": 3.2})
        return out
    anchor = first("slope", "valley", "lowest", "downhill", "descent", "minimum", "loss")
    if anchor and first("valley", "lowest", "downhill", "minimum", "slope", "descent"):
        out.append({"kind": "curve", "value": "0.3", "at": f"word:{anchor}", "dur": 4.2})
        return out
    anchor = first("knobs", "parameters", "weights", "settings")
    if anchor:
        out.append({"kind": "sliders", "label": "loss", "at": f"word:{anchor}", "dur": 3.6})
        return out
    anchor = first("scale", "grows", "bigger", "larger")
    if anchor:
        out.append({"kind": "bars", "at": f"word:{anchor}", "dur": 3.0})
    return out


def heuristic_beat(scene: dict[str, Any]) -> SceneBeat:
    narration = str(scene.get("narration") or "")
    people = []
    for m in re.finditer(r"\b([A-Z][a-z]{2,})\b(?=\s+(?:wrote|invented|proved|showed|noticed|discovered|built))", narration):
        people.append(m.group(1))
    return SceneBeat(
        scene_id=str(scene.get("id")),
        people=people,
        numbers=[m.group(1) for m in YEAR.finditer(narration)],
        concepts=[w for w in narration.split() if norm_word(w) in {k for _, ks in KIT_KEYWORDS for k in ks}],
    )


def heuristic_visual(
    index: int, total: int, scene: dict[str, Any], beat: SceneBeat, variant: int = 0
) -> SceneVisual:
    """One scene's shot from the cinematic grammar: always moving camera, period grade for archive."""
    narration = str(scene.get("narration") or "")
    data: dict[str, Any] = {"camera": [], "cues": []}
    kit = pick_kit(narration)
    year = beat.numbers[0] if beat.numbers else None
    person_anchor = first_anchor(narration, beat.people)
    move_cycle = ["pushIn", "orbit", "pullOut", "crane"]
    move = move_cycle[(index + variant) % len(move_cycle)]
    if beat.people:
        data["backdrop"] = {
            "kind": "archive",
            "query": beat.people[0],
            "treatment": "cutout",
            "grade": "sepia",
        }
        data["grade"] = {"look": "sepia", "grain": 0.3, "vignette": 0.5}
        data["camera"].append({"move": "pushIn", "at": person_anchor or 0.3, "dur": 3.0, "amount": 0.24})
        data["transitionOut"] = {"kind": "lightLeak", "hue": 30}
    elif kit:
        data["world"] = {"kit": kit, "params": {}}
        data["camera"].append({"move": move, "at": 0.2, "dur": 3.5, "amount": 0.26})
        data["grade"] = {"look": "dusk" if kit == "terrain" else "film", "grain": 0.2, "vignette": 0.4}
    elif (index + variant) % 2 == 1 and str(scene.get("type")) not in INFO_DENSE_TYPES | {"cta"}:
        kit = "orbit"  # generic "the system / the model" scene: a glowing core instead of a stock photo
        data["world"] = {"kit": kit, "params": {}}
        data["camera"].append({"move": move, "at": 0.2, "dur": 3.5, "amount": 0.24})
        data["grade"] = {"look": "film", "grain": 0.2, "vignette": 0.4}
    else:
        data["backdrop"] = {"kind": "gradient", "grade": ["film", "cool", "dusk"][(index + variant) % 3]}
        data["camera"].append({"move": move, "at": 0.2, "dur": 3.0, "amount": 0.2})
        data["grade"] = {"look": "film", "grain": 0.15, "vignette": 0.35}
    cut_at = mid_anchor(narration)
    if cut_at and str(scene.get("type")) not in INFO_DENSE_TYPES | {"cta"}:
        # Second shot: same subject from a different angle, so the picture changes every few seconds.
        alt = {"pushIn": "orbit", "orbit": "pullOut", "pullOut": "crane", "crane": "pushIn"}[move]
        shot: dict[str, Any] = {
            "at": cut_at,
            "cut": ["flash", "whip"][(index + variant) % 2],
            "camera": [{"move": alt, "at": 0.1, "dur": 3.0, "amount": 0.3}],
            "grade": data["grade"],
        }
        if "world" in data:
            shot["world"] = {"kit": data["world"]["kit"], "params": {"angle": 1}}
        elif "backdrop" in data and data["backdrop"].get("kind") == "archive":
            shot["backdrop"] = {**data["backdrop"], "treatment": "parallax"}
        else:
            shot["backdrop"] = {"kind": "gradient", "grade": "dusk"}
        data["shots"] = [shot]
    if str(scene.get("type")) not in INFO_DENSE_TYPES | {"cta"}:
        motifs = pick_graphics(narration)
        if motifs:
            data["motifs"] = motifs
    plain = [n for n in beat.numbers if n != year]
    if plain:
        impact = first_anchor(narration, [plain[0]])
        if impact:
            data["camera"].append({"move": "shake", "at": impact, "dur": 0.5, "amount": 0.5})
    if year:
        anchor = first_anchor(narration, [year])
        if anchor:
            data["cues"].append({"at": anchor, "do": "eraTicker", "value": year})
    if index < total - 1 and "transitionOut" not in data:
        data["transitionOut"] = {"kind": TRANSITIONS[(index + variant) % len(TRANSITIONS)], "hue": 210}
    if index == total - 1:
        data.pop("transitionOut", None)
    return SceneVisual.model_validate(data)


def enforce_budget(visuals: dict[str, SceneVisual], budget: VisualBudget) -> list[str]:
    """Downgrade expensive shots until the reel fits. Returns human readable notes."""
    notes: list[str] = []

    def total_cost() -> float:
        return sum(budget.cost_of(v) for v in visuals.values())

    clips = [sid for sid, v in visuals.items() if v.backdrop and v.backdrop.kind == "clip"]
    for sid in clips[budget.max_clips:]:
        b = visuals[sid].backdrop
        assert b is not None
        b.kind = "still"
        b.treatment = "parallax"
        notes.append(f"{sid}: clip downgraded to parallax still (max_clips={budget.max_clips})")
    stills = [sid for sid, v in visuals.items() if v.backdrop and v.backdrop.kind == "still"]
    for sid in stills[budget.max_stills:]:
        b = visuals[sid].backdrop
        assert b is not None
        b.kind = "gradient"
        b.treatment = None
        notes.append(f"{sid}: still downgraded to gradient (max_stills={budget.max_stills})")
    for sid, v in visuals.items():
        if total_cost() <= budget.max_gpu_minutes:
            break
        if v.backdrop and v.backdrop.kind == "clip" and v.backdrop.engine == "wan":
            v.backdrop.engine = "ltx"
            notes.append(f"{sid}: wan downgraded to ltx (GPU minutes)")
    for sid, v in visuals.items():
        if total_cost() <= budget.max_gpu_minutes:
            break
        if v.backdrop and v.backdrop.kind == "clip":
            v.backdrop.kind = "still"
            v.backdrop.treatment = "parallax"
            notes.append(f"{sid}: clip downgraded to still (GPU minutes)")
    return notes
