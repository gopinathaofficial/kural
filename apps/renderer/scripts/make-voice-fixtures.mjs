// Generate 6 x ~8 s Kokoro am_michael clips for GPU voice tests.
import fs from "node:fs";
import path from "node:path";
import { KokoroTTS } from "kokoro-js";

const PROMPTS = {
  neutral: "A hash map stores keys and values, and finds them in constant time on average.",
  excited: "This one trick made my API ten times faster, and you can use it today!",
  curious: "Have you ever wondered what actually happens when you type a URL and press enter?",
  serious: "If you skip input validation here, you are opening the door to a real security incident.",
  playful: "Spoiler: the bug was a missing semicolon. It is always the semicolon.",
  emphatic: "Do not, and I mean do not, store passwords in plain text. Ever.",
};

function floatToWav(samples, sampleRate) {
  const n = samples.length;
  const buf = Buffer.alloc(44 + n * 2);
  buf.write("RIFF", 0);
  buf.writeUInt32LE(36 + n * 2, 4);
  buf.write("WAVE", 8);
  buf.write("fmt ", 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36);
  buf.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    buf.writeInt16LE(Math.round(s * 32767), 44 + i * 2);
  }
  return buf;
}

const outDir = process.env.VOICE_FIXTURE_DIR || "/data/fixtures/voice";
fs.mkdirSync(outDir, { recursive: true });
const model = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", {
  dtype: "q8",
  device: "cpu",
});

for (const [emotion, text] of Object.entries(PROMPTS)) {
  const audio = await model.generate(`${text} ${text}`, { voice: "am_michael", speed: 0.95 });
  const wav = floatToWav(audio.audio, audio.sampling_rate);
  const dest = path.join(outDir, `${emotion}.wav`);
  fs.writeFileSync(dest, wav);
  const seconds = audio.audio.length / audio.sampling_rate;
  console.log(`${emotion} -> ${dest} (${seconds.toFixed(2)}s)`);
}
