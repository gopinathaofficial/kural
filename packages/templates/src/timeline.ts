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
  /** Absolute URL or Remotion static path of the scene voiceover. */
  audioFile?: string;
  /** Legacy studio timelines stored the voiceover path here. Code scenes also use `file` as a filename. */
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
  /** Procedural sound design track, present when scenes carry `visual` cues. */
  sfx?: string;
  voice?: string;
  speed?: number;
  /** light (default) or dark. */
  theme?: "light" | "dark";
  /** Optional bold hook text drawn on the thumbnail. */
  hook?: string;
  thumbHook?: string;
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

export type ReelProps = {
  timeline: TimelineT;
};

export const sceneById = (timeline: TimelineT, id: string): SceneT => {
  const sc = timeline.scenes.find((s) => s.id === id);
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

/** Voiceover path: prefer audioFile, else a legacy wav `file`. */
export const sceneAudioSrc = (scene: SceneT): string | undefined => {
  if (typeof scene.audioFile === "string" && scene.audioFile) return scene.audioFile;
  if (typeof scene.file === "string" && (scene.file.startsWith("http") || scene.file.endsWith(".wav"))) {
    return scene.file;
  }
  return undefined;
};

export const isRemoteSrc = (src: string): boolean =>
  src.startsWith("http://") || src.startsWith("https://") || src.startsWith("/");
