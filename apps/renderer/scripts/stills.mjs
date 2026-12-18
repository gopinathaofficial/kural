// Renders QA stills of the real "Reel" composition (bundles once) into out/stills/.
// Usage: node scripts/stills.mjs [frame ...]   (no args = default checkpoints)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import { ensureBrowser, renderStill, selectComposition } from "@remotion/renderer";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "out", "stills");
fs.mkdirSync(OUT, { recursive: true });

const frames = process.argv.slice(2).map(Number).filter((n) => Number.isFinite(n));
const DEFAULT_FRAMES = [
  70, 150, 300, 470, 620, 700, 800, 900, 950, 1010, 1080, 1150, 1220, 1300, 1330, 1380, 1420, 1460, 1490,
];
const list = frames.length ? frames : DEFAULT_FRAMES;

await ensureBrowser();
const serveUrl = await bundle({
  entryPoint: path.join(ROOT, "src", "index.ts"),
  onProgress: () => undefined,
});
const composition = await selectComposition({ serveUrl, id: "Reel", logLevel: "error" });
console.log(`Composition ${composition.id}: ${composition.width}x${composition.height} @ ${composition.fps}fps, ${composition.durationInFrames} frames`);
const maxFrame = composition.durationInFrames - 1;

for (const frame of list) {
  if (frame < 0 || frame > maxFrame) {
    console.log(`skip frame ${frame} (out of range 0..${maxFrame})`);
    continue;
  }
  const output = path.join(OUT, `f-${String(frame).padStart(4, "0")}.png`);
  await renderStill({
    composition,
    serveUrl,
    output,
    frame,
    imageFormat: "png",
    chromiumOptions: { gl: "swangle" },
    logLevel: "error",
  });
  console.log(`rendered ${frame} (${(frame / composition.fps).toFixed(2)}s) -> ${path.relative(ROOT, output)}`);
}
