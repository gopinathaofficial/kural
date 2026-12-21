import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { glMode } from "./gl";

type Word = { w: string; start: number; end: number };
type Holder = { world?: unknown; camera?: unknown; worldClip?: string; at?: number | string };
type Scene = {
  id: string;
  start: number;
  duration: number;
  durationInFrames: number;
  words?: Word[];
  visual?: Holder & { shots?: Holder[] };
};
type Timeline = { fps: number; scenes: Scene[] };

/** Bump when a world kit's look changes so cached clips are not reused. */
const BAKE_VERSION = "w5";

const norm = (x: string) => x.replace(/[^A-Za-z0-9']/g, "").toLowerCase();

function anchorSeconds(scene: Scene, at: number | string | undefined): number {
  if (typeof at === "string" && at.startsWith("word:")) {
    const hit = (scene.words ?? []).find((w) => norm(w.w) === norm(at.slice(5)));
    return hit ? Math.max(0, hit.start - scene.start) : 0;
  }
  const n = Number(at ?? 0);
  return Number.isFinite(n) ? n : 0;
}

type Job = { holder: Holder; scene: Scene };

/** One bake job per 3D shot: the scene's base world plus any world inside `visual.shots`. */
function jobsFor(scene: Scene, fps: number): Job[] {
  const v = scene.visual;
  if (!v) return [];
  const total = scene.duration;
  const cuts = (v.shots ?? [])
    .map((s) => ({ s, at: Math.min(total - 0.4, Math.max(0.4, anchorSeconds(scene, s.at))) }))
    .sort((a, b) => a.at - b.at);
  const parts: Array<{ holder: Holder; start: number; end: number }> = [
    { holder: v, start: 0, end: cuts[0]?.at ?? total },
    ...cuts.map((c, i) => ({ holder: c.s, start: c.at, end: cuts[i + 1]?.at ?? total })),
  ];
  return parts
    .filter((p) => p.holder.world)
    .map((p) => {
      const dur = Math.max(0.1, p.end - p.start);
      // Same arithmetic as SceneFrame: the render sequence is rounded the same way (+2 frames on the last shot).
      const frames = Math.max(1, Math.round(dur * fps) + (p.end === total ? 2 : 0));
      return {
        holder: p.holder,
        scene: {
          ...scene,
          start: scene.start + p.start,
          duration: dur,
          durationInFrames: frames,
          visual: { world: p.holder.world, camera: p.holder.camera },
        },
      };
    });
}

export function worldBakeKey(scene: Scene, fps: number): string {
  const payload = JSON.stringify({
    v: BAKE_VERSION,
    fps,
    frames: scene.durationInFrames,
    world: scene.visual?.world,
    camera: scene.visual?.camera,
    start: scene.start,
    words: scene.words,
  });
  return createHash("sha256").update(payload).digest("hex").slice(0, 16);
}

/**
 * Render each 3D world once to an mp4 under <data>/assets/worlds and point the scene at it. The final
 * render then decodes a video instead of running WebGL for every frame, and re-renders reuse the clip.
 * A per-reel budget of seconds keeps the GPU/CPU time bounded; scenes beyond it render live.
 */
export async function bakeWorlds(opts: {
  timeline: Timeline;
  serveUrl: string;
  dataDir: string;
  origin: string;
  concurrency: number;
  onProgress?: (p: number) => void;
  log?: (msg: string) => void;
}): Promise<{ baked: string[]; cached: string[]; skipped: string[] }> {
  const out = { baked: [] as string[], cached: [] as string[], skipped: [] as string[] };
  if (process.env.WORLD_BAKE === "0") return out;
  const budget = Number(process.env.WORLD_BAKE_MAX_SECONDS ?? 60);
  const { timeline } = opts;
  const dir = path.join(opts.dataDir, "assets", "worlds");
  fs.mkdirSync(dir, { recursive: true });
  const todo = timeline.scenes.flatMap((s) => jobsFor(s, timeline.fps));
  let spent = 0;
  for (const [i, { holder, scene }] of todo.entries()) {
    const key = worldBakeKey(scene, timeline.fps);
    const file = path.join(dir, `${key}.mp4`);
    const seconds = scene.durationInFrames / timeline.fps;
    if (!fs.existsSync(file)) {
      if (spent + seconds > budget) {
        out.skipped.push(scene.id);
        continue;
      }
      const inputProps = { scene };
      const composition = await selectComposition({
        serveUrl: opts.serveUrl,
        id: "WorldShot",
        inputProps,
        logLevel: "error",
      });
      const tmp = `${file}.part.mp4`;
      await renderMedia({
        composition,
        serveUrl: opts.serveUrl,
        codec: "h264",
        crf: 16,
        outputLocation: tmp,
        inputProps,
        concurrency: opts.concurrency,
        chromiumOptions: { gl: glMode() },
        logLevel: "error",
      });
      fs.renameSync(tmp, file);
      spent += seconds;
      out.baked.push(scene.id);
      opts.log?.(`baked world ${scene.id} (${seconds.toFixed(1)}s) -> ${key}`);
    } else {
      out.cached.push(scene.id);
    }
    holder.worldClip = `${opts.origin.replace(/\/$/, "")}/files/data/assets/worlds/${key}.mp4`;
    opts.onProgress?.((i + 1) / todo.length);
  }
  return out;
}
