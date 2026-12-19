// Verify prebuilt cloned-voice WAVs exist for every narrated scene.
import fs from "node:fs";
import path from "node:path";

export function verifyPrebuiltAudio(doc, jobDir) {
  const scenes = Array.isArray(doc?.scenes) ? doc.scenes : [];
  const missing = [];
  for (const scene of scenes) {
    if (!scene?.narration) continue;
    const wav = path.join(jobDir, "audio", `${scene.id}.wav`);
    if (!fs.existsSync(wav)) missing.push(scene.id);
  }
  if (missing.length) {
    throw new Error(`prebuilt audio missing for scenes: ${missing.join(", ")}`);
  }
  const sidecar = path.join(jobDir, "word-timings.json");
  if (!fs.existsSync(sidecar)) return undefined;
  return JSON.parse(fs.readFileSync(sidecar, "utf8"));
}
