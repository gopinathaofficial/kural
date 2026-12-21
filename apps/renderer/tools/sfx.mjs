// Procedural sound design: whooshes, impacts and ticks synthesized from sines and seeded noise.
// 100% original (no samples). Events are derived from each scene's `visual` block:
//   transitionOut -> whoosh at the cut, cues eraTicker -> tick, camera shake -> impact,
//   stat scene with visual -> impact on the number.
import fs from "node:fs";
import path from "node:path";
import { isDirectRun, slugFromEnv, studioJobDir } from "./content.mjs";

const SR = 44100;
const TAU = Math.PI * 2;
const norm = (s) => String(s).replace(/[^A-Za-z0-9']/g, "").toLowerCase();

function wordStart(scene, anchor) {
  if (typeof anchor === "string" && anchor.startsWith("word:")) {
    const target = norm(anchor.slice(5));
    const hit = (scene.words ?? []).find((w) => norm(w.w) === target);
    return hit ? hit.start : scene.start;
  }
  const n = Number(anchor);
  return scene.start + (Number.isFinite(n) ? n : 0);
}

/** Pure: timeline -> sorted [{ kind, t }] in absolute seconds. */
export function planSfx(timeline) {
  const events = [];
  const scenes = timeline?.scenes ?? [];
  scenes.forEach((sc, i) => {
    const v = sc.visual;
    if (!v || typeof v !== "object") return;
    if (v.transitionOut && v.transitionOut.kind && v.transitionOut.kind !== "none" && i < scenes.length - 1) {
      events.push({ kind: "whoosh", t: sc.start + sc.duration - 0.25 });
    }
    for (const sh of v.shots ?? []) {
      if ((sh.cut ?? "flash") !== "none") events.push({ kind: "swish", t: wordStart(sc, sh.at ?? 1) - 0.04 });
    }
    if ((v.overlay ?? "hero") === "hero" && v.hero?.text) events.push({ kind: "hit", t: wordStart(sc, v.hero.at ?? 0.15) });
    for (const m of v.motifs ?? []) events.push({ kind: "tick", t: wordStart(sc, m.at ?? 0.3) });
    for (const cue of v.cues ?? []) {
      if (cue.do === "eraTicker") events.push({ kind: "tick", t: wordStart(sc, cue.at ?? 0.2) });
    }
    for (const cam of v.camera ?? []) {
      if (cam.move === "shake") events.push({ kind: "impact", t: wordStart(sc, cam.at ?? 0.2) });
    }
    if (sc.type === "stat") events.push({ kind: "impact", t: sc.start + 0.35 });
  });
  return events.filter((e) => e.t >= 0).sort((a, b) => a.t - b.t);
}

function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296 - 0.5;
  };
}

function render(kind, seed) {
  const rand = rng(seed);
  const dur = kind === "whoosh" ? 0.7 : kind === "impact" ? 0.9 : kind === "swish" ? 0.3 : kind === "hit" ? 0.35 : 0.12;
  const n = Math.floor(SR * dur);
  const out = new Float32Array(n);
  let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const p = i / n;
    if (kind === "whoosh") {
      const env = Math.sin(Math.PI * p) ** 1.6;
      const k = 0.02 + 0.5 * p * p; // lowpass opens as it sweeps
      lp += k * (rand() * 2 - lp);
      out[i] = lp * env * 0.9;
    } else if (kind === "swish") {
      const env = Math.sin(Math.PI * p) ** 2;
      lp += (0.1 + 0.6 * p) * (rand() * 2 - lp);
      out[i] = lp * env * 0.8;
    } else if (kind === "hit") {
      const env = Math.exp(-t * 14);
      out[i] = (Math.sin(TAU * (70 + 60 * Math.exp(-t * 30)) * t) * 0.8 + rand() * Math.exp(-t * 80) * 0.35) * env;
    } else if (kind === "impact") {
      const env = Math.exp(-t * 6);
      const f = 48 + 90 * Math.exp(-t * 25);
      out[i] = (Math.sin(TAU * f * t) * 0.9 + rand() * Math.exp(-t * 40) * 0.5) * env;
    } else {
      const env = Math.exp(-t * 45);
      out[i] = Math.sin(TAU * 2200 * t) * env * 0.35;
    }
  }
  return out;
}

export async function sfx(timeline, jobDir) {
  const events = planSfx(timeline);
  const lengthSec = Math.ceil((timeline?.totalSeconds ?? 60) + 1);
  const N = SR * lengthSec;
  const mix = new Float32Array(N);
  events.forEach((e, idx) => {
    const clip = render(e.kind, 1234 + idx * 17);
    const start = Math.floor(e.t * SR);
    for (let i = 0; i < clip.length && start + i < N; i++) mix[start + i] += clip[i];
  });
  for (let i = 0; i < N; i++) mix[i] = Math.tanh(mix[i] * 1.4);
  const buf = Buffer.alloc(44 + N * 2);
  buf.write("RIFF", 0);
  buf.writeUInt32LE(36 + N * 2, 4);
  buf.write("WAVE", 8);
  buf.write("fmt ", 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(SR, 24);
  buf.writeUInt32LE(SR * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36);
  buf.writeUInt32LE(N * 2, 40);
  for (let i = 0; i < N; i++) {
    buf.writeInt16LE(Math.round(Math.max(-1, Math.min(1, Math.tanh(mix[i] * 1.2))) * 32767), 44 + i * 2);
  }
  const out = path.join(jobDir, "audio", "sfx.wav");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, buf);
  return { path: out, events: events.length };
}

export const hasSfx = (timeline) => planSfx(timeline).length > 0;

if (isDirectRun(import.meta.url)) {
  const slug = slugFromEnv();
  const jobDir = studioJobDir(slug);
  const timeline = JSON.parse(fs.readFileSync(path.join(jobDir, "timeline.json"), "utf8"));
  sfx(timeline, jobDir).then((r) => console.log(`Wrote ${r.path} (${r.events} events)`));
}
