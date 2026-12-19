import type { TimelineT, WordT } from "../timeline";
import { DEFAULT_BRAND, type BrandKit } from "./types";

const FPS = 30;

function words(tokens: string[], start: number, span: number): WordT[] {
  const step = span / Math.max(1, tokens.length);
  return tokens.map((w, i) => ({
    w,
    start: Math.round((start + i * step) * 1000) / 1000,
    end: Math.round((start + (i + 1) * step) * 1000) / 1000,
  }));
}

/** Six-second preview used by the Brand Kit editor Player. */
export function buildDemoTimeline(brand: BrandKit = DEFAULT_BRAND): TimelineT {
  const intro = brand.intro.enabled ? brand.intro.duration_s : 0;
  const outro = brand.outro.enabled ? brand.outro.duration_s : 0;
  const titleStart = intro;
  const keyStart = intro + 2;
  const ctaStart = intro + 4;
  const totalSeconds = intro + 6 + outro;

  const titleWords = words(["Brand", "preview", "for", "your", "channel"], titleStart + 0.15, 1.6);
  const keyWords = words(["Keep", "the", "handle", "visible"], keyStart + 0.15, 1.6);
  const ctaWords = words(["Follow", "for", "more"], ctaStart + 0.15, 1.5);

  const meta = {
    slug: "brand-demo",
    brand,
    handle: brand.handle,
    category: brand.pillars[0]?.label ?? "TECH",
    title: brand.name,
    hashtags: ["#brand"],
    music: "",
    theme: "light" as const,
    brandVersion: brand.version,
    pillar: brand.pillars[0]?.key,
  };

  return {
    meta: meta as unknown as TimelineT["meta"],
    fps: FPS,
    width: 1080,
    height: 1920,
    totalSeconds,
    totalFrames: Math.max(1, Math.round(totalSeconds * FPS)),
    scenes: [
      {
        id: "title",
        type: "title",
        start: titleStart,
        duration: 2,
        fromFrame: Math.round(titleStart * FPS),
        durationInFrames: Math.round(2 * FPS),
        narration: "Brand preview for your channel",
        headline: brand.name,
        sub: brand.handle,
        eyebrow: "BRAND KIT",
        words: titleWords,
      },
      {
        id: "key",
        type: "keypoint",
        start: keyStart,
        duration: 2,
        fromFrame: Math.round(keyStart * FPS),
        durationInFrames: Math.round(2 * FPS),
        narration: "Keep the handle visible",
        term: brand.handle,
        definition: "Shown on the header, captions, watermark and outro.",
        words: keyWords,
      },
      {
        id: "cta",
        type: "cta",
        start: ctaStart,
        duration: 2,
        fromFrame: Math.round(ctaStart * FPS),
        durationInFrames: Math.round(2 * FPS),
        narration: "Follow for more",
        kicker: "BRAND",
        line1: "Follow",
        line2: "for more",
        follow: "Follow",
        words: ctaWords,
      },
    ],
    chunks: [
      {
        text: titleWords.map((w) => w.w).join(" "),
        start: titleWords[0].start,
        end: titleWords[titleWords.length - 1].end,
        words: titleWords,
      },
      {
        text: keyWords.map((w) => w.w).join(" "),
        start: keyWords[0].start,
        end: keyWords[keyWords.length - 1].end,
        words: keyWords,
      },
      {
        text: ctaWords.map((w) => w.w).join(" "),
        start: ctaWords[0].start,
        end: ctaWords[ctaWords.length - 1].end,
        words: ctaWords,
      },
    ],
  };
}
