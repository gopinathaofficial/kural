// Measures generated VO clips (ffprobe) and writes src/timeline.generated.json:
// scene schedule, per-word timings (proportional estimate), caption chunks.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { ROOT, loadContent, slugFromEnv, validateContent } from "./content.mjs";

const FPS = 30;
const WIDTH = 1080;
const HEIGHT = 1920;
const PRE = 0.35; // silence before the first scene
const TAIL = 0.5; // beat after each scene's narration
const POST = 0.8; // tail after the last scene

const slug = slugFromEnv();
if (!slug) throw new Error("No content found (add a content/*.reel.mjs file or set $REEL)");
const content = validateContent(await loadContent(slug));
const AUDIO_DIR = path.join(ROOT, "public", "audio", slug);

const round3 = (n) => Math.round(n * 1000) / 1000;

function wavDuration(file) {
  const out = execFileSync("ffprobe", [
    "-v", "error",
    "-show_entries", "format=duration",
    "-of", "default=nw=1:nk=1",
    file,
  ]).toString().trim();
  const d = parseFloat(out);
  if (!isFinite(d)) throw new Error(`Could not read duration of ${file}`);
  return d;
}

const display = (s) => (s.caption ?? s.narration ?? "").replaceAll("V S Code", "VS Code");

// ---- 1. Schedule scenes ----
let cursor = PRE;
const scenes = [];
for (const sc of content.scenes) {
  let contentDur = 0;
  let file = null;
  if (sc.narration) {
    const abs = path.join(AUDIO_DIR, `${sc.id}.wav`);
    if (!fs.existsSync(abs)) throw new Error(`Missing audio for "${sc.id}" (run "npm run tts" first)`);
    contentDur = wavDuration(abs);
    file = `audio/${slug}/${sc.id}.wav`;
  } else if (typeof sc.duration === "number") {
    contentDur = sc.duration;
  } else {
    contentDur = 4; // default length for visual-only scenes
  }
  const duration = round3(contentDur + TAIL);
  scenes.push({
    id: sc.id,
    type: sc.type,
    narration: sc.narration ?? null,
    captionText: sc.narration ? display(sc) : null,
    file,
    start: round3(cursor),
    duration,
    contentDur: round3(contentDur),
    authorProps: authorProps(sc),
  });
  cursor += duration;
}
const totalSeconds = round3(cursor + POST);

// ---- 2. Word timings (proportional within each narration) ----
for (const sc of scenes) {
  sc.words = [];
  if (!sc.captionText) continue;
  const tokens = sc.captionText.split(/\s+/).filter(Boolean);
  const weights = tokens.map((w) => {
    let wt = w.replace(/[^A-Za-z0-9]/g, "").length + 1.5;
    if (/[,;:]$/.test(w)) wt += 2.0;
    if (/[.?!]$/.test(w)) wt += 3.0;
    return wt;
  });
  const sum = weights.reduce((a, b) => a + b, 0);
  let t = sc.start;
  tokens.forEach((token, i) => {
    const d = (sc.contentDur * weights[i]) / sum;
    sc.words.push({ w: token, start: round3(t), end: round3(t + d) });
    t += d;
  });
}

// ---- 3. Caption chunks (max ~5 words, break on punctuation) ----
const chunks = [];
for (const sc of scenes) {
  if (!sc.words.length) continue;
  let cur = [];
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
// make each chunk live until the next chunk starts (contiguous caption coverage)
for (let i = 0; i < chunks.length; i++) {
  chunks[i].end = i < chunks.length - 1 ? chunks[i + 1].start : round3(cursor);
}

// ---- 4. Frames ----
const totalFrames = Math.round(totalSeconds * FPS);
const outScenes = scenes.map((sc) => {
  const fromFrame = Math.round(sc.start * FPS);
  const endFrame = Math.round((sc.start + sc.duration) * FPS);
  return {
    id: sc.id,
    type: sc.type,
    start: sc.start,
    duration: sc.duration,
    fromFrame,
    durationInFrames: endFrame - fromFrame,
    ...(sc.narration != null ? { narration: sc.narration } : {}),
    ...(sc.file ? { file: sc.file } : {}),
    words: sc.words,
    ...sc.authorProps,
  };
});

const out = {
  meta: { ...content.meta, music: `audio/${slug}/music.wav` },
  fps: FPS,
  width: WIDTH,
  height: HEIGHT,
  totalSeconds,
  totalFrames,
  scenes: outScenes,
  chunks,
};

const target = path.join(ROOT, "src", "template", "timeline.generated.json");
fs.mkdirSync(path.dirname(target), { recursive: true });
fs.writeFileSync(target, JSON.stringify(out, null, 2));

console.log(`Wrote ${path.relative(ROOT, target)}`);
console.log(`Total: ${totalSeconds}s = ${totalFrames} frames @ ${FPS}fps`);
for (const sc of outScenes) {
  console.log(
    `  ${sc.id.padEnd(11)} ${sc.type.padEnd(11)} from ${String(sc.fromFrame).padStart(4)}  (${sc.start.toFixed(2)}s, ${sc.duration.toFixed(2)}s)${sc.narration ? "  " + sc.narration.slice(0, 42) + "…" : "  (visual)"}`,
  );
}
console.log(`  chunks: ${chunks.length}`);

function authorProps(sc) {
  const RESERVED = ["id", "type", "narration", "caption", "duration"];
  const p = {};
  for (const [k, v] of Object.entries(sc)) if (!RESERVED.includes(k)) p[k] = v;
  return p;
}
