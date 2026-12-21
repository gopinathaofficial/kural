import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import type { TransitionOutT } from "./types";

export const TRANSITION_FRAMES = 18;

/**
 * Overlay centred on a scene cut. It never changes timing, so narration audio stays aligned.
 * Peak coverage is at the middle frame, where the cut happens.
 */
export const TransitionOverlay: React.FC<{ spec: TransitionOutT }> = ({ spec }) => {
  const frame = useCurrentFrame();
  const mid = TRANSITION_FRAMES / 2;
  const a = interpolate(frame, [0, mid, TRANSITION_FRAMES], [0, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const hue = spec.hue ?? 30;
  if (spec.kind === "none") return null;
  if (spec.kind === "flash") {
    return <AbsoluteFill style={{ background: "#fff", opacity: a * 0.85, pointerEvents: "none" }} />;
  }
  if (spec.kind === "whip") {
    const x = interpolate(frame, [0, TRANSITION_FRAMES], [-120, 120]);
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: a,
          background: `linear-gradient(90deg, transparent, hsla(${hue},90%,70%,0.55), transparent)`,
          transform: `translateX(${x}%) skewX(-18deg)`,
        }}
      />
    );
  }
  const burn = spec.kind === "filmBurn";
  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        opacity: a,
        mixBlendMode: "screen",
        background: burn
          ? `radial-gradient(circle at 50% 60%, hsla(${hue + 15},100%,70%,0.95), hsla(${hue},100%,45%,0.6) 45%, transparent 75%)`
          : `radial-gradient(ellipse at ${20 + a * 60}% 30%, hsla(${hue},100%,65%,0.9), hsla(${hue + 25},100%,55%,0.45) 40%, transparent 70%)`,
      }}
    />
  );
};
