// Local TTS with Kokoro (onnx-community/Kokoro-82M-v1.0-ONNX via kokoro-js).
// Generates one WAV per narrated scene into public/audio/<slug>/.
import fs from "node:fs";
import path from "node:path";
import { KokoroTTS } from "kokoro-js";
import { ROOT, loadContent, slugFromEnv } from "./content.mjs";

const slug = slugFromEnv();
if (!slug) throw new Error("No content found (add a content/*.reel.mjs file or set $REEL)");
const content = await loadContent(slug);
const { voice = "af_heart", speed = 1.1 } = content.meta;

const AUDIO_DIR = path.join(ROOT, "public", "audio", slug);
fs.mkdirSync(AUDIO_DIR, { recursive: true });

function floatToWav(samples, sampleRate) {
  const n = samples.length;
  const buf = Buffer.alloc(44 + n * 2);
  buf.write("RIFF", 0);
  buf.writeUInt32LE(36 + n * 2, 4);
  buf.write("WAVE", 8);
  buf.write("fmt ", 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20); // PCM
  buf.writeUInt16LE(1, 22); // mono
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36);
  buf.writeUInt32LE(n * 2, 40);
  let peak = 0;
  for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(samples[i]));
  const gain = peak > 0 ? 0.9 / peak : 1;
  for (let i = 0; i < n; i++) {
    const s = Math.max(-1, Math.min(1, samples[i] * gain));
    buf.writeInt16LE(Math.round(s * 32767), 44 + i * 2);
  }
  return buf;
}

const narrated = content.scenes.filter((s) => s.narration);
console.log(`Loading Kokoro model... (voice=${voice}, speed=${speed}, ${narrated.length} scenes)`);
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", {
  dtype: "q8",
  device: "cpu",
});

for (const scene of narrated) {
  const audio = await tts.generate(scene.narration, { voice, speed });
  const wav = floatToWav(audio.audio, audio.sampling_rate);
  const outFile = path.join(AUDIO_DIR, `${scene.id}.wav`);
  fs.writeFileSync(outFile, wav);
  console.log(`${scene.id} -> ${slug}/${scene.id}.wav  (${(audio.audio.length / audio.sampling_rate).toFixed(2)}s)`);
}
console.log("TTS done.");
