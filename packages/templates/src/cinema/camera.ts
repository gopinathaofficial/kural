import { wordLocal, type SceneT } from "../timeline";
import type { CameraMoveT } from "./types";

export type CameraState = {
  /** 2D zoom multiplier. */
  scale: number;
  /** 2D pan in px. */
  x: number;
  y: number;
  /** Degrees. */
  rot: number;
  /** Orbit angle in radians (3D). */
  orbit: number;
  /** Vertical crane offset (3D units). */
  crane: number;
  /** Field-of-view multiplier (dolly zoom, 3D). */
  fov: number;
  /** Blur amount 0..1 for rack focus. */
  blur: number;
};

export const IDLE_CAMERA: CameraState = { scale: 1, x: 0, y: 0, rot: 0, orbit: 0, crane: 0, fov: 1, blur: 0 };

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
const easeInOut = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);

export function resolveAnchor(at: number | string | undefined, scene: SceneT, fallback = 0): number {
  if (typeof at === "string" && at.startsWith("word:")) return wordLocal(scene, at.slice(5)).start;
  const n = Number(at ?? fallback);
  return Number.isFinite(n) ? n : fallback;
}

/** Deterministic pseudo noise in [-1, 1]. */
export function noise1(t: number, seed = 0): number {
  const s = Math.sin(t * 12.9898 + seed * 78.233) * 43758.5453;
  return (s - Math.floor(s)) * 2 - 1;
}

/**
 * Pure camera solver: a gentle idle drift (the camera never fully stops) plus every
 * move, each eased over its window. Safe for both the 2D and 3D layers.
 */
export function cameraAt(moves: CameraMoveT[] | undefined, scene: SceneT, t: number, total: number): CameraState {
  const cam: CameraState = { ...IDLE_CAMERA };
  const drift = clamp01(t / Math.max(0.01, total));
  cam.scale = 1 + 0.025 * drift;
  cam.x = Math.sin(t * 0.7) * 6;
  cam.y = Math.cos(t * 0.5) * 4;

  for (const m of moves ?? []) {
    const start = resolveAnchor(m.at, scene, 0);
    const dur = Math.max(0.1, Number(m.dur ?? 2.5));
    const amount = Number(m.amount ?? 0.1);
    const raw = clamp01((t - start) / dur);
    const p = easeInOut(raw);
    switch (m.move) {
      case "pushIn":
        cam.scale += amount * p;
        break;
      case "pullOut":
        cam.scale += amount * (1 - p);
        break;
      case "dollyZoom":
        cam.scale += amount * p;
        cam.fov *= 1 + amount * 4 * p;
        break;
      case "orbit":
        cam.orbit += amount * 6 * p;
        break;
      case "crane":
        cam.crane += amount * 20 * p;
        cam.y -= amount * 300 * p;
        break;
      case "pan":
        cam.x += amount * 1080 * (p - 0.5);
        break;
      case "shake": {
        if (t >= start && t <= start + dur) {
          const falloff = 1 - raw;
          cam.x += noise1(t * 30, 1) * amount * 120 * falloff;
          cam.y += noise1(t * 30, 2) * amount * 120 * falloff;
          cam.rot += noise1(t * 30, 3) * amount * 4 * falloff;
        }
        break;
      }
      case "rackFocus":
        cam.blur = Math.max(cam.blur, raw < 1 ? 1 - Math.abs(raw * 2 - 1) : 0);
        break;
    }
  }
  return cam;
}

export const cameraTransform = (c: CameraState): string =>
  `translate(${c.x.toFixed(2)}px, ${c.y.toFixed(2)}px) rotate(${c.rot.toFixed(3)}deg) scale(${c.scale.toFixed(4)})`;
