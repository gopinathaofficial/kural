"""Face-track crop plan for reframing landscape footage."""

from __future__ import annotations

from typing import Any, Literal

ALPHA = 0.15
MAX_SPEED_FRAC = 0.08


def _out_size(out: str) -> tuple[int, int]:
    if out == "16x9":
        return 1920, 1080
    if out == "1x1":
        return 1080, 1080
    return 1080, 1920


def _largest(boxes: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not boxes:
        return None
    return max(boxes, key=lambda box: float(box.get("w") or 0) * float(box.get("h") or 0))


def crop_plan(
    faces_json: list[dict[str, Any]] | dict[str, Any],
    src_w: int,
    src_h: int,
    out: Literal["9x16", "16x9", "1x1"] | str = "9x16",
) -> list[dict[str, float]]:
    """Return 5 fps crop keyframes `{t, cx, cy, scale}` in source pixels."""
    samples: list[dict[str, Any]]
    if isinstance(faces_json, dict):
        raw = faces_json.get("faces") or faces_json.get("samples") or []
        samples = list(raw) if isinstance(raw, list) else []
    else:
        samples = list(faces_json)

    out_w, out_h = _out_size(str(out))
    src_aspect = src_w / max(src_h, 1)
    out_aspect = out_w / max(out_h, 1)
    # Scale so the output crop covers the source after zoom=1.
    if src_aspect > out_aspect:
        scale = out_h / max(src_h, 1)
        crop_w = out_w / scale
        crop_h = float(src_h)
    else:
        scale = out_w / max(src_w, 1)
        crop_w = float(src_w)
        crop_h = out_h / scale

    cx = src_w / 2.0
    cy = src_h / 2.0
    last_t: float | None = None
    keys: list[dict[str, float]] = []
    max_step_base = MAX_SPEED_FRAC * src_w

    ordered = sorted(samples, key=lambda item: float(item.get("t") or 0.0))
    if not ordered:
        return [{"t": 0.0, "cx": cx, "cy": cy, "scale": round(scale, 4)}]

    for sample in ordered:
        t = float(sample.get("t") or 0.0)
        boxes = sample.get("boxes") or []
        face = _largest(boxes if isinstance(boxes, list) else [])
        if face is None:
            target_x = src_w / 2.0
            target_y = src_h / 2.0
        else:
            target_x = (float(face.get("x") or 0) + float(face.get("w") or 0) / 2.0) * (
                src_w if float(face.get("x") or 0) <= 1.5 else 1.0
            )
            target_y = (float(face.get("y") or 0) + float(face.get("h") or 0) / 2.0) * (
                src_h if float(face.get("y") or 0) <= 1.5 else 1.0
            )
            # Boxes may already be in pixels.
            if float(face.get("w") or 0) > 1.5:
                target_x = float(face.get("x") or 0) + float(face.get("w") or 0) / 2.0
                target_y = float(face.get("y") or 0) + float(face.get("h") or 0) / 2.0

        cx = cx + ALPHA * (target_x - cx)
        cy = cy + ALPHA * (target_y - cy)
        if last_t is not None:
            dt = max(1e-3, t - last_t)
            max_step = max_step_base * dt
            dx = cx - keys[-1]["cx"]
            dy = cy - keys[-1]["cy"]
            if abs(dx) > max_step:
                cx = keys[-1]["cx"] + max_step * (1 if dx > 0 else -1)
            if abs(dy) > max_step:
                cy = keys[-1]["cy"] + max_step * (1 if dy > 0 else -1)
        half_w = crop_w / 2.0
        half_h = crop_h / 2.0
        cx = min(max(cx, half_w), src_w - half_w)
        cy = min(max(cy, half_h), src_h - half_h)
        keys.append(
            {
                "t": round(t, 3),
                "cx": round(cx, 3),
                "cy": round(cy, 3),
                "scale": round(scale, 4),
            }
        )
        last_t = t
    return keys
