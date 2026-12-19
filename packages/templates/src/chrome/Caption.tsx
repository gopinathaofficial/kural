import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { C } from "../theme";
import { useTimeline } from "../timeline-context";
import type { Chunk, WordT } from "../timeline";

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

function regroup(words: WordT[], size: number): Chunk[] {
  const chunks: Chunk[] = [];
  for (let i = 0; i < words.length; i += size) {
    const slice = words.slice(i, i + size);
    if (!slice.length) continue;
    chunks.push({
      text: slice.map((w) => w.w).join(" "),
      start: slice[0].start,
      end: slice[slice.length - 1].end,
      words: slice,
    });
  }
  return chunks;
}

/** Caption bar with karaoke, bold_pop, and minimal presets. */
export const Caption: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const timeline = useTimeline();
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  const style = brand.captionStyle;

  const sourceChunks =
    style === "bold_pop"
      ? regroup(
          timeline.scenes.flatMap((sc) => sc.words ?? []),
          3,
        )
      : timeline.chunks;

  const chunk = sourceChunks.find((c) => t >= c.start && t < c.end);
  if (!chunk) return null;

  const fade = style === "minimal" ? clamp((t - chunk.start) / 0.18, 0, 1) * clamp((chunk.end - t) / 0.18, 0, 1) : 1;

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        top: 1172,
        display: "flex",
        justifyContent: "center",
        padding: "0 70px",
        opacity: fade,
      }}
    >
      <div
        data-qa="caption"
        data-caption-style={style}
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
          columnGap: style === "bold_pop" ? 14 : 17,
          rowGap: 4,
          width: 940,
          maxWidth: 940,
          fontFamily: fonts.sans,
          fontWeight: style === "minimal" ? 600 : 800,
          fontSize: style === "bold_pop" ? 70 : 62,
          lineHeight: 1.14,
          letterSpacing: -1,
          textAlign: "center",
          textTransform: style === "minimal" ? "lowercase" : "none",
        }}
      >
        {chunk.words.map((w, i) => {
          const spoken = t >= w.start;
          const active = t >= w.start && t < w.end;
          const p = active ? clamp((t - w.start) / Math.max(0.01, w.end - w.start), 0, 1) : 0;
          const karaokeScale = active ? 1 + 0.07 * Math.sin(Math.PI * p) : 1;
          const popScale = active ? 1.18 : 1;
          const scale = style === "bold_pop" ? popScale : style === "minimal" ? 1 : karaokeScale;
          const color =
            style === "minimal" ? C.ink : active ? brand.colors.primary : spoken ? C.ink : C.faint;
          return (
            <span
              key={i}
              style={{
                display: "inline-block",
                color,
                transform: `translateY(${style === "karaoke" && active ? -3 * Math.sin(Math.PI * p) : 0}px) scale(${scale})`,
                WebkitTextStroke: style === "bold_pop" ? `6px ${C.ink}` : undefined,
                paintOrder: style === "bold_pop" ? "stroke fill" : undefined,
                textShadow: style === "bold_pop" ? `0 6px 0 ${C.ink}` : undefined,
              }}
            >
              {style === "minimal" ? w.w.toLowerCase() : w.w}
            </span>
          );
        })}
      </div>
    </div>
  );
};
