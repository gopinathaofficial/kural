import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { F } from "../fonts";
import { C } from "../theme";
import { useTimeline } from "../timeline-context";

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

/** Word-by-word karaoke caption bar (bottom area, safe above the Reels UI). */
export const Caption: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const timeline = useTimeline();

  const chunk = timeline.chunks.find((c) => t >= c.start && t < c.end);
  if (!chunk) return null;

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
      }}
    >
      <div
        data-qa="caption"
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
          columnGap: 17,
          rowGap: 4,
          width: 940,
          maxWidth: 940,
          fontFamily: F.sans,
          fontWeight: 800,
          fontSize: 62,
          lineHeight: 1.14,
          letterSpacing: -1,
          textAlign: "center",
        }}
      >
        {chunk.words.map((w, i) => {
          const spoken = t >= w.start;
          const active = t >= w.start && t < w.end;
          const p = active ? clamp((t - w.start) / Math.max(0.01, w.end - w.start), 0, 1) : 0;
          const scale = active ? 1 + 0.07 * Math.sin(Math.PI * p) : 1;
          return (
            <span
              key={i}
              style={{
                display: "inline-block",
                color: active ? C.primary : spoken ? C.ink : C.faint,
                transform: `translateY(${active ? -3 * Math.sin(Math.PI * p) : 0}px) scale(${scale})`,
              }}
            >
              {w.w}
            </span>
          );
        })}
      </div>
    </div>
  );
};
