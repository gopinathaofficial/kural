// Measures generated VO clips (ffprobe) and writes jobDir/timeline.json:
// scene schedule, per-word timings, caption chunks.
//
// buildTimeline(doc, jobDir, options?)
//   options.audioBaseUrl     absolute prefix, e.g. http://127.0.0.1:3100/files/jobs/<id>
//                            audio URLs become `${audioBaseUrl}/audio/<scene>.wav`
//   options.assetBaseUrl     absolute prefix for relative backdrop assets, e.g. http://host/files/data
//   options.audioPathPrefix  relative static prefix for studio, e.g. "studio/multithreading"
//                            audio paths become `${prefix}/audio/<scene>.wav` (Remotion staticFile)
//
// Optional word timings (faster-whisper shape) via options.wordTimings.
// If omitted, word times are estimated proportionally from the WAV duration.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { planSfx } from "./sfx.mjs";
import { ROOT, isDirectRun, loadContent, slugFromEnv, studioJobDir, validateContent } from "./content.mjs";

const FPS = 30;
const WIDTH = 1080;
const HEIGHT = 1920;
const PRE = 0.35; // silence before the first scene
const TAIL = 0.5; // beat after each scene's narration
const POST = 0.8; // tail after the last scene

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

// Backdrop files live under the shared data dir as relative paths (assets/<key>.png).
// Remotion needs absolute URLs, so resolve them against options.assetBaseUrl.
function resolveAsset(options, value) {
  if (typeof value !== "string" || !value || !options.assetBaseUrl) return value;
  if (/^(https?:|data:|blob:)/.test(value)) return value;
  if (value.includes("..")) throw new Error(`asset path escapes data dir: ${value}`);
  return `${String(options.assetBaseUrl).replace(/\/$/, "")}/${value.replace(/^\//, "")}`;
}

function authorProps(sc, options = {}) {
  const RESERVED = ["id", "type", "narration", "caption", "duration"];
  const p = {};
  for (const [k, v] of Object.entries(sc)) if (!RESERVED.includes(k)) p[k] = v;
  const fix = (backdrop) =>
    backdrop && {
      ...backdrop,
      ...Object.fromEntries(
        ["src", "depth", "matte"].filter((k) => backdrop[k]).map((k) => [k, resolveAsset(options, backdrop[k])]),
      ),
    };
  if (p.visual?.backdrop) p.visual = { ...p.visual, backdrop: fix(p.visual.backdrop) };
  if (Array.isArray(p.visual?.shots)) {
    p.visual = { ...p.visual, shots: p.visual.shots.map((sh) => (sh.backdrop ? { ...sh, backdrop: fix(sh.backdrop) } : sh)) };
  }
  if (Array.isArray(p.visual?.motifs)) {
    p.visual = { ...p.visual, motifs: p.visual.motifs.map((m) => (m.src ? { ...m, src: resolveAsset(options, m.src) } : m)) };
  }
  return p;
}

function mediaUrl(options, name) {
  if (options.audioBaseUrl) {
    return `${String(options.audioBaseUrl).replace(/\/$/, "")}/audio/${name}`;
  }
  const prefix = String(options.audioPathPrefix ?? "").replace(/\/$/, "");
  return prefix ? `${prefix}/audio/${name}` : `audio/${name}`;
}

/**
 * Optional precomputed word timings. faster-whisper shape:
 *
 * {
 *   "scenes": {
 *     "<sceneId>": {
 *       "words": [
 *         { "word": "Hello", "start": 0.00, "end": 0.32, "probability": 0.98 },
 *         { "w": "world", "start": 0.32, "end": 0.61 }
 *       ]
 *     }
 *   }
 * }
 *
 * Also accepted:
 *   { "<sceneId>": { "words": [ ... ] } }
 *   { "scenes": [ { "id": "<sceneId>", "words": [ ... ] } ] }
 *
 * `start` / `end` are seconds relative to that scene's WAV (scene-local).
 * The builder offsets them by the scene start on the reel clock.
 * A scene with no timings keeps the proportional estimate.
 * `word` or `w` is the token text. Extra faster-whisper fields are ignored.
 */
function wordsForScene(sceneId, captionText, start, contentDur, wordTimings) {
  const raw = lookupSceneWords(wordTimings, sceneId);
  if (raw?.length) {
    return raw.map((item) => {
      const token = String(item.word ?? item.w ?? "").trim();
      const localStart = Number(item.start);
      const localEnd = Number(item.end);
      return {
        w: token,
        start: round3(start + (Number.isFinite(localStart) ? localStart : 0)),
        end: round3(start + (Number.isFinite(localEnd) ? localEnd : localStart || 0)),
      };
    }).filter((w) => w.w);
  }
  return proportionalWords(captionText, start, contentDur);
}

function lookupSceneWords(wordTimings, sceneId) {
  if (!wordTimings || typeof wordTimings !== "object") return null;
  if (Array.isArray(wordTimings.scenes)) {
    const hit = wordTimings.scenes.find((s) => s && s.id === sceneId);
    return Array.isArray(hit?.words) ? hit.words : null;
  }
  const bag = wordTimings.scenes && typeof wordTimings.scenes === "object" ? wordTimings.scenes : wordTimings;
  const entry = bag?.[sceneId];
  if (Array.isArray(entry)) return entry;
  if (entry && Array.isArray(entry.words)) return entry.words;
  return null;
}

function proportionalWords(captionText, start, contentDur) {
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

/**
 * Build the Remotion timeline for a reel document.
 * Reads WAVs from jobDir/audio and writes jobDir/timeline.json.
 */
export function buildTimeline(doc, jobDir, options = {}) {
  const content = validateContent(doc);
  const audioDir = path.join(jobDir, "audio");

  const brand = content.meta && typeof content.meta.brand === "object" && content.meta.brand ? content.meta.brand : null;
  const introOn = Boolean(brand?.intro?.enabled);
  const outroOn = Boolean(brand?.outro?.enabled);
  const introDur = introOn ? Number(brand.intro.duration_s ?? 0.8) || 0 : 0;
  const outroDur = outroOn ? Number(brand.outro.duration_s ?? 1.2) || 0 : 0;

  let cursor = PRE + introDur;
  const scenes = [];
  for (const sc of content.scenes) {
    let contentDur = 0;
    let audioFile = null;
    if (sc.narration) {
      const abs = path.join(audioDir, `${sc.id}.wav`);
      if (!fs.existsSync(abs)) throw new Error(`Missing audio for "${sc.id}" (run tts first)`);
      contentDur = wavDuration(abs);
      audioFile = mediaUrl(options, `${sc.id}.wav`);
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
      audioFile,
      start: round3(cursor),
      duration,
      contentDur: round3(contentDur),
      authorProps: authorProps(sc, options),
    });
    cursor += duration;
  }
  const totalSeconds = round3(cursor + POST + outroDur);

  for (const sc of scenes) {
    sc.words = sc.captionText ? wordsForScene(sc.id, sc.captionText, sc.start, sc.contentDur, options.wordTimings) : [];
  }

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
  for (let i = 0; i < chunks.length; i++) {
    chunks[i].end = i < chunks.length - 1 ? chunks[i + 1].start : round3(cursor);
  }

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
      ...(sc.audioFile ? { audioFile: sc.audioFile } : {}),
      words: sc.words,
      ...sc.authorProps,
    };
  });

  const out = {
    meta: { ...content.meta, music: mediaUrl(options, "music.wav") },
    fps: FPS,
    width: WIDTH,
    height: HEIGHT,
    totalSeconds,
    totalFrames,
    scenes: outScenes,
    chunks,
  };

  if (planSfx(out).length > 0) out.meta.sfx = mediaUrl(options, "sfx.wav");

  fs.mkdirSync(jobDir, { recursive: true });
  const target = path.join(jobDir, "timeline.json");
  fs.writeFileSync(target, JSON.stringify(out, null, 2));
  return out;
}

if (isDirectRun(import.meta.url)) {
  const slug = slugFromEnv();
  if (!slug) throw new Error("No content found (add a fixtures/*.reel.json file or set $REEL)");
  loadContent(slug)
    .then((raw) => {
      const content = validateContent(raw);
      const jobDir = studioJobDir(slug);
      const timeline = buildTimeline(content, jobDir, { audioPathPrefix: `studio/${slug}` });
      const generated = path.join(ROOT, "src", "timeline.generated.json");
      fs.mkdirSync(path.dirname(generated), { recursive: true });
      fs.writeFileSync(generated, JSON.stringify(timeline, null, 2));
      console.log(`Wrote ${path.relative(ROOT, path.join(jobDir, "timeline.json"))}`);
      console.log(`Wrote ${path.relative(ROOT, generated)}`);
      console.log(`Total: ${timeline.totalSeconds}s = ${timeline.totalFrames} frames @ ${timeline.fps}fps`);
      for (const sc of timeline.scenes) {
        console.log(
          `  ${sc.id.padEnd(11)} ${sc.type.padEnd(11)} from ${String(sc.fromFrame).padStart(4)}  (${sc.start.toFixed(2)}s, ${sc.duration.toFixed(2)}s)${sc.narration ? "  " + sc.narration.slice(0, 42) + "…" : "  (visual)"}`,
        );
      }
      console.log(`  chunks: ${timeline.chunks.length}`);
    })
    .catch((err) => {
      console.error(err);
      process.exit(1);
    });
}
