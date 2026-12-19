// Local TTS with Kokoro (onnx-community/Kokoro-82M-v1.0-ONNX via kokoro-js).
// tts(doc, jobDir) writes one WAV per narrated scene into jobDir/audio/.
import fs from "node:fs";
import path from "node:path";
import { KokoroTTS } from "kokoro-js";
import { isDirectRun, loadContent, slugFromEnv, studioJobDir, validateContent } from "./content.mjs";

let modelPromise = null;

function getModel() {
  if (!modelPromise) {
    modelPromise = KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", {
      dtype: "q8",
      device: "cpu",
    });
  }
  return modelPromise;
}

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

/**
 * Generate voiceover WAVs for every narrated scene.
 * Writes jobDir/audio/<sceneId>.wav. Reuses a process-wide Kokoro model.
 */
export async function tts(doc, jobDir) {
  const content = validateContent(doc);
  const { voice = "af_heart", speed = 1.1 } = content.meta ?? {};
  const audioDir = path.join(jobDir, "audio");
  fs.mkdirSync(audioDir, { recursive: true });

  const narrated = content.scenes.filter((s) => s.narration);
  if (narrated.length === 0) {
    console.log("TTS skipped (no narrated scenes).");
    return;
  }

  console.log(`Loading Kokoro model... (voice=${voice}, speed=${speed}, ${narrated.length} scenes)`);
  const model = await getModel();

  for (const scene of narrated) {
    const audio = await model.generate(scene.narration, { voice, speed });
    const wav = floatToWav(audio.audio, audio.sampling_rate);
    const outFile = path.join(audioDir, `${scene.id}.wav`);
    fs.writeFileSync(outFile, wav);
    console.log(`${scene.id} -> ${outFile}  (${(audio.audio.length / audio.sampling_rate).toFixed(2)}s)`);
  }
  console.log("TTS done.");
}

if (isDirectRun(import.meta.url)) {
  const slug = slugFromEnv();
  if (!slug) throw new Error("No content found (add a fixtures/*.reel.json file or set $REEL)");
  loadContent(slug)
    .then((content) => tts(content, studioJobDir(slug)))
    .catch((err) => {
      console.error(err);
      process.exit(1);
    });
}
