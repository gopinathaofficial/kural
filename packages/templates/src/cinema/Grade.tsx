import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { GradeLook, GradeT } from "./types";

export const LOOK_FILTER: Record<GradeLook, string> = {
  none: "none",
  film: "contrast(1.08) saturate(1.08)",
  sepia: "sepia(0.85) contrast(1.05) brightness(0.92)",
  cool: "saturate(0.9) hue-rotate(8deg) brightness(0.95)",
  dusk: "saturate(1.15) contrast(1.1) hue-rotate(-8deg) brightness(0.9)",
};

const LOOK_TINT: Partial<Record<GradeLook, string>> = {
  sepia: "rgba(120,72,20,0.14)",
  cool: "rgba(40,80,160,0.12)",
  dusk: "rgba(160,60,120,0.10)",
};

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

/** Vignette + seeded per-frame film grain + optional color wash. Pure function of the frame. */
export const Grade: React.FC<{ grade?: GradeT }> = ({ grade }) => {
  const frame = useCurrentFrame();
  const look = grade?.look ?? "none";
  const vignette = clamp01(grade?.vignette ?? 0.35);
  const grain = clamp01(grade?.grain ?? 0);
  const tint = LOOK_TINT[look];
  const seed = frame % 7;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {tint ? <AbsoluteFill style={{ background: tint, mixBlendMode: "soft-light" }} /> : null}
      {grain > 0 ? (
        <svg
          width="100%"
          height="100%"
          style={{ position: "absolute", inset: 0, opacity: grain * 0.5, mixBlendMode: "overlay" }}
        >
          <filter id={`grain-${seed}`}>
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={seed} stitchTiles="stitch" />
            <feColorMatrix type="saturate" values="0" />
          </filter>
          <rect width="100%" height="100%" filter={`url(#grain-${seed})`} />
        </svg>
      ) : null}
      <AbsoluteFill
        style={{ background: `radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(0,0,0,${vignette}) 100%)` }}
      />
    </AbsoluteFill>
  );
};
