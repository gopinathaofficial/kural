export type SurfaceName = "bowl" | "saddle" | "ridge" | "noise";
export const SURFACES: readonly SurfaceName[] = ["bowl", "saddle", "ridge", "noise"];

/** Half-extent of the terrain in world units. */
export const EXTENT = 5;

export function surfaceHeight(surface: SurfaceName, x: number, z: number): number {
  switch (surface) {
    case "saddle":
      return 0.12 * (x * x - z * z);
    case "ridge":
      return 0.5 * Math.cos(x * 0.9) + 0.08 * z * z - 0.5;
    case "noise":
      return 0.22 * (x * x + z * z) * 0.5 + 0.35 * Math.sin(x * 1.3) * Math.cos(z * 1.1);
    case "bowl":
    default:
      return 0.09 * (x * x + z * z);
  }
}

function gradient(surface: SurfaceName, x: number, z: number): [number, number] {
  const e = 1e-3;
  return [
    (surfaceHeight(surface, x + e, z) - surfaceHeight(surface, x - e, z)) / (2 * e),
    (surfaceHeight(surface, x, z + e) - surfaceHeight(surface, x, z - e)) / (2 * e),
  ];
}

export type PathPoint = { x: number; y: number; z: number };

const clampExtent = (v: number) => Math.max(-EXTENT, Math.min(EXTENT, v));

/**
 * Precomputed gradient descent path (deterministic). `lr` above the stability limit
 * overshoots and bounces, which is what the "step size too big" shot shows.
 */
export function descentPath(
  surface: SurfaceName,
  start: [number, number],
  steps: number,
  lr: number,
): PathPoint[] {
  const n = Math.max(1, Math.min(200, Math.floor(steps)));
  let x = clampExtent(start[0]);
  let z = clampExtent(start[1]);
  const pts: PathPoint[] = [{ x, y: surfaceHeight(surface, x, z), z }];
  for (let i = 0; i < n; i++) {
    const [gx, gz] = gradient(surface, x, z);
    x = clampExtent(x - lr * gx);
    z = clampExtent(z - lr * gz);
    pts.push({ x, y: surfaceHeight(surface, x, z), z });
  }
  return pts;
}

/** Position along a polyline at progress p in [0,1], smooth between vertices. */
export function sampleAlong(path: PathPoint[], p: number): PathPoint {
  if (path.length === 1) return path[0];
  const f = Math.max(0, Math.min(1, p)) * (path.length - 1);
  const i = Math.min(path.length - 2, Math.floor(f));
  const k = f - i;
  const s = k * k * (3 - 2 * k);
  const a = path[i];
  const b = path[i + 1];
  return { x: a.x + (b.x - a.x) * s, y: a.y + (b.y - a.y) * s, z: a.z + (b.z - a.z) * s };
}
