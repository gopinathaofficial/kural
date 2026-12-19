import type { FootageEdl, FootageWord } from "./types";

export function remapWords(edl: FootageEdl): FootageWord[] {
  const kept = edl.words.filter((word) => !word.removed);
  const out: FootageWord[] = [];
  let cursor = 0;
  for (const segment of edl.segments) {
    const span = Math.max(0, segment.src_out - segment.src_in);
    for (const word of kept) {
      const mid = (word.start + word.end) / 2;
      if (mid < segment.src_in || mid > segment.src_out) continue;
      const localStart = Math.max(0, word.start - segment.src_in);
      const localEnd = Math.min(span, Math.max(localStart, word.end - segment.src_in));
      out.push({
        w: word.w,
        start: Math.round((cursor + localStart) * 1000) / 1000,
        end: Math.round((cursor + localEnd) * 1000) / 1000,
      });
    }
    cursor += span;
  }
  return out.sort((a, b) => a.start - b.start);
}

export function edlDuration(edl: FootageEdl): number {
  return edl.segments.reduce((sum, segment) => sum + Math.max(0, segment.src_out - segment.src_in), 0);
}

export function outputSize(output: FootageEdl["output"]): { width: number; height: number } {
  if (output === "16x9") return { width: 1920, height: 1080 };
  if (output === "1x1") return { width: 1080, height: 1080 };
  return { width: 1080, height: 1920 };
}
