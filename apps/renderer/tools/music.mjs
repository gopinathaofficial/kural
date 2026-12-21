// Procedurally generates a quiet, royalty-free ambient pad (jobDir/audio/music.wav).
// No samples, no third-party audio: pure sine synthesis, so it is 100% original.
// music(timeline, jobDir) keeps the event loop free so the HTTP server can answer health checks.
import fs from "node:fs";
import path from "node:path";
import { isDirectRun, slugFromEnv, studioJobDir } from "./content.mjs";

const SR = 44100;

const midi = (m) => 440 * Math.pow(2, (m - 69) / 12);
// Am9 / Fmaj7 / Cmaj7 / Gadd9 (soft, cinematic)
const MOODS = {
  calm: {
    chords: [
      { root: 45, notes: [57, 64, 67, 71, 72] },
      { root: 41, notes: [53, 60, 64, 67, 69] },
      { root: 48, notes: [55, 64, 67, 71, 72] },
      { root: 43, notes: [55, 62, 64, 69, 71] },
    ],
    chordDur: 7.5,
    arpStep: 0.375,
  },
  focus: {
    chords: [
      { root: 48, notes: [55, 60, 64, 67, 71] },
      { root: 43, notes: [50, 55, 59, 62, 67] },
      { root: 45, notes: [52, 57, 60, 64, 69] },
      { root: 41, notes: [48, 53, 57, 60, 65] },
    ],
    chordDur: 6.0,
    arpStep: 0.3,
  },
  upbeat: {
    chords: [
      { root: 48, notes: [60, 64, 67, 72, 76] },
      { root: 53, notes: [57, 60, 65, 69, 72] },
      { root: 55, notes: [59, 62, 67, 71, 74] },
      { root: 50, notes: [57, 62, 65, 69, 74] },
    ],
    chordDur: 4.0,
    arpStep: 0.22,
  },
};
const TAU = Math.PI * 2;

function moodOf(timeline, options = {}) {
  const name = String(options.mood || timeline?.meta?.musicMood || timeline?.meta?.music || "calm");
  return MOODS[name] || MOODS.calm;
}

function chordAt(t, mood) {
  return mood.chords[Math.floor(t / mood.chordDur) % mood.chords.length];
}
function chordFade(t, mood) {
  const local = t % mood.chordDur;
  const a = Math.min(1, local / 1.6);
  const r = Math.min(1, (mood.chordDur - local) / 1.8);
  return Math.max(0, Math.min(a, r));
}

function yieldLoop() {
  return new Promise((resolve) => setImmediate(resolve));
}

/**
 * Synthesize the music bed for a timeline and write jobDir/audio/music.wav.
 */
export async function music(timeline, jobDir, options = {}) {
  const mood = moodOf(timeline, options);
  const lengthSec = Math.ceil((timeline?.totalSeconds ?? 75) + 2);
  const OUT = path.join(jobDir, "audio", "music.wav");
  const N = Math.ceil(SR * lengthSec);

  const L = new Float32Array(N);
  const R = new Float32Array(N);

  const CHUNK = SR; // 1 second of samples between yields
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    const ch = chordAt(t, mood);
    const fade = chordFade(t, mood);
    const lfo = 0.82 + 0.18 * Math.sin(TAU * 0.11 * t);
    let l = 0;
    let r = 0;

    const sub = 0.16 * Math.sin(TAU * midi(ch.root + 12) * t);
    l += sub;
    r += sub;

    ch.notes.forEach((m, k) => {
      const f = midi(m);
      const amp = (0.105 / (1 + k * 0.35)) * fade;
      const det = 1 + (k % 2 === 0 ? 0.0015 : -0.0015);
      l += amp * (Math.sin(TAU * f * t + k) + 0.55 * Math.sin(TAU * f * det * t + k * 1.7));
      r += amp * (Math.sin(TAU * f * t + k + 0.35) + 0.55 * Math.sin(TAU * f * (2 - det) * t + k * 1.3));
    });

    const step = Math.floor(t / mood.arpStep);
    const local = t - step * mood.arpStep;
    const env = Math.exp(-local * 6.5) * Math.min(1, local * 90);
    const arpNote = ch.notes[(step * 2 + Math.floor(step / 3)) % ch.notes.length] + 12;
    const fa = midi(arpNote);
    const arpAmp = 0.055 * env;
    const pan = 0.5 + 0.35 * Math.sin(step * 1.3);
    const arpSig = arpAmp * (Math.sin(TAU * fa * t) + 0.25 * Math.sin(TAU * fa * 2 * t));
    l += arpSig * (1 - pan) * 1.6;
    r += arpSig * pan * 1.6;

    l *= lfo * 0.8;
    r *= lfo * 0.8;
    L[i] = Math.tanh(l * 1.6) / 1.6;
    R[i] = Math.tanh(r * 1.6) / 1.6;

    if (i > 0 && i % CHUNK === 0) await yieldLoop();
  }

  let peak = 0;
  for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
  const gain = peak > 0 ? 0.24 / peak : 1;

  const edge = Math.floor(SR * 1.2);
  const edgeGain = (i) => (i < edge ? i / edge : i > N - edge ? (N - i) / edge : 1);

  const buf = Buffer.alloc(44 + N * 4);
  buf.write("RIFF", 0);
  buf.writeUInt32LE(36 + N * 4, 4);
  buf.write("WAVE", 8);
  buf.write("fmt ", 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(2, 22);
  buf.writeUInt32LE(SR, 24);
  buf.writeUInt32LE(SR * 4, 28);
  buf.writeUInt16LE(4, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36);
  buf.writeUInt32LE(N * 4, 40);
  for (let i = 0; i < N; i++) {
    const g = gain * edgeGain(i);
    const sl = Math.max(-1, Math.min(1, L[i] * g));
    const sr = Math.max(-1, Math.min(1, R[i] * g));
    buf.writeInt16LE(Math.round(sl * 32767), 44 + i * 4);
    buf.writeInt16LE(Math.round(sr * 32767), 44 + i * 4 + 2);
  }
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, buf);
  console.log(`Wrote ${OUT} (${lengthSec}s, ${SR}Hz stereo, peak-normalized to 0.24)`);
  return OUT;
}

if (isDirectRun(import.meta.url)) {
  const slug = slugFromEnv();
  if (!slug) throw new Error("No content found (add a fixtures/*.reel.json file or set $REEL)");
  const jobDir = studioJobDir(slug);
  const timelinePath = path.join(jobDir, "timeline.json");
  if (!fs.existsSync(timelinePath)) throw new Error(`Missing ${timelinePath} (run npm run timeline first)`);
  const timeline = JSON.parse(fs.readFileSync(timelinePath, "utf8"));
  const cli = timeline.meta?.sfx ? import("./sfx.mjs").then((m) => m.sfx(timeline, jobDir)) : Promise.resolve();
  cli.then(() => music(timeline, jobDir)).catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
