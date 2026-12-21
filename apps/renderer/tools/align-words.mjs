// Optional helper: if a Whisper CLI is installed, write jobDir/word-timings.json.
// The required contract is that buildTimeline accepts precomputed timings.
// This script is not part of the render server path.
//
// Usage: node tools/align-words.mjs <jobDir>
// Looks for `whisper` or `faster-whisper` on PATH. Each scene WAV is transcribed
// and stored as { scenes: { [id]: { words: [{ word, start, end }] } } }.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const jobDir = process.argv[2];
if (!jobDir) {
  console.error("usage: node tools/align-words.mjs <jobDir>");
  process.exit(1);
}

function which(cmd) {
  const res = spawnSync("bash", ["-lc", `command -v ${cmd}`], { encoding: "utf8" });
  return res.status === 0 ? res.stdout.trim() : "";
}

const bin = which("faster-whisper") || which("whisper");
if (!bin) {
  console.error("No whisper CLI on PATH. Pass precomputed timings to buildTimeline instead.");
  process.exit(2);
}

const audioDir = path.join(jobDir, "audio");
const scenes = {};
for (const file of fs.readdirSync(audioDir).filter((f) => f.endsWith(".wav") && f !== "music.wav" && f !== "sfx.wav")) {
  const id = file.replace(/\.wav$/, "");
  const wav = path.join(audioDir, file);
  const outDir = path.join(jobDir, "whisper");
  fs.mkdirSync(outDir, { recursive: true });
  const args = bin.endsWith("faster-whisper")
    ? [wav, "--model", "small.en", "--output_format", "json", "--word_timestamps", "True", "--output_dir", outDir]
    : [wav, "--model", "small.en", "--output_format", "json", "--word_timestamps", "True", "--output_dir", outDir];
  const run = spawnSync(bin, args, { encoding: "utf8" });
  if (run.status !== 0) {
    console.error(run.stderr || run.stdout);
    process.exit(run.status ?? 1);
  }
  const jsonPath = path.join(outDir, `${id}.json`);
  if (!fs.existsSync(jsonPath)) {
    console.error(`whisper did not write ${jsonPath}`);
    process.exit(1);
  }
  const parsed = JSON.parse(fs.readFileSync(jsonPath, "utf8"));
  const words = [];
  for (const seg of parsed.segments ?? []) {
    for (const w of seg.words ?? []) words.push({ word: w.word ?? w.w, start: w.start, end: w.end });
  }
  if (!words.length && Array.isArray(parsed.words)) {
    for (const w of parsed.words) words.push({ word: w.word ?? w.w, start: w.start, end: w.end });
  }
  scenes[id] = { words };
}

const out = { scenes };
fs.writeFileSync(path.join(jobDir, "word-timings.json"), JSON.stringify(out, null, 2));
console.log(`Wrote ${path.join(jobDir, "word-timings.json")}`);
