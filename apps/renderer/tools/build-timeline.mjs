// Measures generated VO clips (ffprobe) and writes jobDir/timeline.json:
// scene schedule, per-word timings, caption chunks.
//
// buildTimeline(doc, jobDir, options?)
//   options.audioBaseUrl     absolute prefix, e.g. http://127.0.0.1:3100/files/jobs/<id>
//                            audio URLs become `${audioBaseUrl}/audio/<scene>.wav`
//   options.audioPathPrefix  relative static prefix for studio, e.g. "studio/multithreading"
//                            audio paths become `${prefix}/audio/<scene>.wav` (Remotion staticFile)
//
// Optional word timings (faster-whisper shape) are accepted in M9 via options.wordTimings.
// See the comment on applyWordTimings once that lands; until then timings are proportional.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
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

function authorProps(sc) {
  const RESERVED = ["id", "type", "narration", "caption", "duration"];
  const p = {};
  for (const [k, v] of Object.entries(sc)) if (!RESERVED.includes(k)) p[k] = v;
  return p;
}

function mediaUrl(options, name) {
  if (options.audioBaseUrl) {
    return `${String(options.audioBaseUrl).replace(/\/$/, "")}/audio/${name}`;
  }
  const prefix = String(options.audioPathPrefix ?? "").replace(/\/$/, "");
  return prefix ? `${prefix}/audio/${name}` : `audio/${name}`;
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

  let cursor = PRE;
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
      authorProps: authorProps(sc),
    });
    cursor += duration;
  }
  const totalSeconds = round3(cursor + POST);

  for (const sc of scenes) {
    sc.words = sc.captionText ? proportionalWords(sc.captionText, sc.start, sc.contentDur) : [];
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
      const generated = path.join(ROOT, "src", "template", "timeline.generated.json");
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
