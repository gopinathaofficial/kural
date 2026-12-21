import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { F } from "../fonts";

/** Year label above a thin scrub line, as in explainer reels. `from` fades in over 0.4s. */
export const EraTicker: React.FC<{ value: string; from: number; progress?: number }> = ({ value, from, progress = 0.5 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const a = interpolate(t, [from, from + 0.4], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div
      data-qa="eraTicker"
      style={{
        position: "absolute",
        top: 196,
        left: 0,
        right: 0,
        textAlign: "center",
        opacity: a,
        transform: `translateY(${(1 - a) * -14}px)`,
        fontFamily: F.display,
        fontWeight: 700,
        fontSize: 54,
        color: "#fff",
        textShadow: "0 2px 18px rgba(0,0,0,0.6)",
      }}
    >
      {value}
      <div style={{ position: "relative", width: 520, height: 2, margin: "14px auto 0", background: "rgba(255,255,255,0.25)" }}>
        <div style={{ position: "absolute", left: `${progress * 100}%`, top: -8, width: 3, height: 18, background: "#60a5fa" }} />
      </div>
    </div>
  );
};
