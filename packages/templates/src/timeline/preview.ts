import type { Chunk, SceneT, TimelineT, WordT } from "../timeline";

const FPS = 30;
const WIDTH = 1080;
const HEIGHT = 1920;
const PRE = 0.35;
const TAIL = 0.5;
const POST = 0.8;

const round3 = (n: number) => Math.round(n * 1000) / 1000;

export type PreviewDoc = {
  meta?: Record<string, unknown>;
  scenes: Array<Record<string, unknown> & { id: string; type: string; narration?: string; duration?: number; tail_s?: number }>;
};

function proportionalWords(captionText: string, start: number, contentDur: number): WordT[] {
  const tokens = captionText.split(/\s+/).filter(Boolean);
  if (!tokens.length) return [];
  const weights = tokens.map((w) => {
    let wt = w.replace(/[^A-Za-z0-9]/g, "").length + 1.5;
    if (/[,;:]$/.test(w)) wt += 2.0;
    if (/[.?!]$/.test(w)) wt += 3.0;
    return wt;
  });
  const sum = weights.reduce((a, b) => a + b, 0);
  let t = start;
  return tokens.map((token, i) => {
    const d = (contentDur * weights[i]) / sum;
    const word = { w: token, start: round3(t), end: round3(t + d) };
    t += d;
    return word;
  });
}

/** Client-side timeline with the same schedule as build-timeline.mjs and no audio. */
export function buildPreviewTimeline(
  doc: PreviewDoc,
  options: { wordsPerSecond?: number } = {},
): TimelineT {
  const wps = options.wordsPerSecond ?? 2.6;
  let cursor = PRE;
  const scenes: SceneT[] = [];
  for (const sc of doc.scenes) {
    const narration = typeof sc.narration === "string" ? sc.narration : "";
    const words = narration.trim() ? narration.trim().split(/\s+/).length : 0;
    const contentDur = narration
      ? Math.max(0.4, words / wps)
      : typeof sc.duration === "number"
        ? sc.duration
        : 4;
    const tail = typeof sc.tail_s === "number" ? sc.tail_s : TAIL;
    const duration = round3(contentDur + tail);
    const start = round3(cursor);
    const fromFrame = Math.round(start * FPS);
    const endFrame = Math.round((start + duration) * FPS);
    const caption = narration ? narration.replaceAll("V S Code", "VS Code") : "";
    scenes.push({
      ...sc,
      id: sc.id,
      type: sc.type,
      start,
      duration,
      fromFrame,
      durationInFrames: Math.max(1, endFrame - fromFrame),
      narration,
      words: caption ? proportionalWords(caption, start, contentDur) : [],
    });
    cursor += duration;
  }
  const totalSeconds = round3(cursor + POST);
  const chunks: Chunk[] = [];
  for (const sc of scenes) {
    if (!sc.words.length) continue;
    let cur: WordT[] = [];
    const flush = () => {
      if (!cur.length) return;
      chunks.push({
        text: cur.map((c) => c.w).join(" "),
        start: round3(Math.max(0, cur[0].start - 0.06)),
        end: round3(cur[cur.length - 1].end),
        words: cur.map((c) => ({ w: c.w, start: c.start, end: c.end })),
      });
      cur = [];
    };
    sc.words.forEach((w, i) => {
      cur.push(w);
      const endsPunct = /[,.?!:;]$/.test(w.w);
      const maxReached = cur.length >= 5;
      const punctBreak = endsPunct && cur.length >= 2;
      const last = i === sc.words.length - 1;
      if (maxReached || punctBreak || last) flush();
    });
  }
  for (let i = 0; i < chunks.length; i++) {
    chunks[i].end = i < chunks.length - 1 ? chunks[i + 1].start : round3(cursor);
  }
  const meta = (doc.meta ?? {}) as TimelineT["meta"];
  return {
    meta: {
      slug: String(meta.slug ?? "preview"),
      brand: typeof meta.brand === "string" && meta.brand.trim() ? meta.brand : "Gopinath",
      handle: typeof meta.handle === "string" ? meta.handle : "",
      category: String(meta.category ?? "TECH"),
      title: String(meta.title ?? "Preview"),
      hashtags: Array.isArray(meta.hashtags) ? meta.hashtags.map(String) : [],
      music: "",
      voice: typeof meta.voice === "string" ? meta.voice : undefined,
      theme: meta.theme === "dark" ? "dark" : "light",
    },
    fps: FPS,
    width: WIDTH,
    height: HEIGHT,
    totalSeconds,
    totalFrames: Math.round(totalSeconds * FPS),
    scenes,
    chunks,
  };
}
