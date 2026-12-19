// Renders frame 15 of the brand demo timeline for each caption preset.
// Usage: node scripts/brand-stills.mjs
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import { ensureBrowser, renderStill, selectComposition } from "@remotion/renderer";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "out", "brand");
fs.mkdirSync(OUT, { recursive: true });

const PRESETS = ["karaoke", "bold_pop", "minimal"];
const FPS = 30;

function words(tokens, start, span) {
  const step = span / Math.max(1, tokens.length);
  return tokens.map((w, i) => ({
    w,
    start: Math.round((start + i * step) * 1000) / 1000,
    end: Math.round((start + (i + 1) * step) * 1000) / 1000,
  }));
}

function demoTimeline(captionStyle) {
  const titleWords = words(["Brand", "preview", "for", "your", "channel"], 0.15, 1.6);
  const brand = {
    id: "default",
    name: "Gopinath",
    handle: "@gopinath",
    mark: "G/",
    colors: { primary: "#2E5BFF", accent2: "#10B981", ink: "#111827", bg: "#F6F7F9", card: "#FFFFFF" },
    fonts: { sans: "Inter", display: "Space Grotesk", mono: "JetBrains Mono" },
    logoPath: null,
    captionStyle,
    watermark: { enabled: true, position: "br", opacity: 0.35 },
    intro: { enabled: false, duration_s: 0.8, sting_path: null },
    outro: { enabled: false, duration_s: 1.2, sting_path: null },
    pillars: [{ key: "frontend", label: "Frontend", accent: "#2E5BFF", icon: "globe" }],
    version: 1,
    active: true,
  };
  return {
    meta: {
      slug: "brand-demo",
      brand,
      handle: brand.handle,
      category: "Frontend",
      title: "Gopinath",
      hashtags: ["#brand"],
      music: "",
      theme: "light",
      brandVersion: 1,
    },
    fps: FPS,
    width: 1080,
    height: 1920,
    totalSeconds: 6,
    totalFrames: 180,
    scenes: [
      {
        id: "title",
        type: "title",
        start: 0,
        duration: 2,
        fromFrame: 0,
        durationInFrames: 60,
        narration: "Brand preview for your channel",
        headline: "Gopinath",
        sub: "@gopinath",
        eyebrow: "BRAND KIT",
        words: titleWords,
      },
      {
        id: "key",
        type: "keypoint",
        start: 2,
        duration: 2,
        fromFrame: 60,
        durationInFrames: 60,
        term: "@gopinath",
        definition: "Shown on the header, captions, watermark and outro.",
        words: words(["Keep", "the", "handle", "visible"], 2.15, 1.6),
      },
      {
        id: "cta",
        type: "cta",
        start: 4,
        duration: 2,
        fromFrame: 120,
        durationInFrames: 60,
        kicker: "BRAND",
        line1: "Follow",
        line2: "for more",
        follow: "Follow",
        words: words(["Follow", "for", "more"], 4.15, 1.5),
      },
    ],
    chunks: [
      {
        text: titleWords.map((w) => w.w).join(" "),
        start: titleWords[0].start,
        end: titleWords[titleWords.length - 1].end,
        words: titleWords,
      },
    ],
  };
}

await ensureBrowser();
const serveUrl = await bundle({
  entryPoint: path.join(ROOT, "src", "index.ts"),
  onProgress: () => undefined,
});

for (const preset of PRESETS) {
  const timeline = demoTimeline(preset);
  const composition = await selectComposition({
    serveUrl,
    id: "Reel",
    inputProps: { timeline },
    logLevel: "error",
  });
  const output = path.join(OUT, `${preset}.png`);
  await renderStill({
    composition: { ...composition, durationInFrames: timeline.totalFrames },
    serveUrl,
    output,
    frame: 15,
    inputProps: { timeline },
    imageFormat: "png",
    chromiumOptions: { gl: "swangle" },
    logLevel: "error",
  });
  const stat = fs.statSync(output);
  if (stat.size <= 20 * 1024) {
    throw new Error(`${output} is ${stat.size} bytes; expected > 20 KB`);
  }
  console.log(`wrote ${path.relative(ROOT, output)} (${stat.size} bytes)`);
}
