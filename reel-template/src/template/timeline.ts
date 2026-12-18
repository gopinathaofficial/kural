import raw from "./timeline.generated.json";

export type WordT = { w: string; start: number; end: number };
export type Chunk = { text: string; start: number; end: number; words: WordT[] };

/** A scene as emitted by tools/build-timeline.mjs: timing fields + the author's inline props. */
export type SceneT = {
  id: string;
  type: string;
  start: number;
  duration: number;
  fromFrame: number;
  durationInFrames: number;
  file?: string;
  narration?: string;
  words: WordT[];
  [key: string]: unknown;
};

export type MetaT = {
  slug: string;
  brand: string;
  handle: string;
  category: string;
  title: string;
  hashtags: string[];
  music: string;
  voice?: string;
  speed?: number;
};

export type TimelineT = {
  meta: MetaT;
  fps: number;
  width: number;
  height: number;
  totalSeconds: number;
  totalFrames: number;
  scenes: SceneT[];
  chunks: Chunk[];
};

export const TL = raw as unknown as TimelineT;

export const sceneById = (id: string): SceneT => {
  const sc = TL.scenes.find((s) => s.id === id);
  if (!sc) throw new Error(`Unknown scene: ${id}`);
  return sc;
};

const norm = (s: string) => s.replace(/[^A-Za-z0-9']/g, "").toLowerCase();

/**
 * Scene-local time window of a spoken word. `nth` picks the nth occurrence
 * of `text` in that scene's narration. Falls back to {0,0} if not found,
 * so scenes without narration still animate safely.
 */
export const wordLocal = (
  scene: SceneT,
  text: string,
  nth = 0,
): { start: number; end: number } => {
  const target = norm(text);
  const matches = scene.words.filter((w) => norm(w.w) === target);
  const hit = matches[nth] ?? matches[matches.length - 1];
  if (!hit) return { start: 0, end: 0 };
  return {
    start: Math.max(0, hit.start - scene.start),
    end: Math.max(0, hit.end - scene.start),
  };
};
