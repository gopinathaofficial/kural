import React from "react";
import { AbsoluteFill } from "remotion";
import { C } from "../theme";

/** Blueprint grid — the calm, diagram-friendly canvas every scene sits on. */
export const GridBg: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: C.bg }}>
    <AbsoluteFill
      style={{
        backgroundImage:
          `linear-gradient(${C.gridLine} 1px, transparent 1px), linear-gradient(90deg, ${C.gridLine} 1px, transparent 1px)`,
        backgroundSize: "60px 60px",
        backgroundPosition: "center center",
      }}
    />
    <AbsoluteFill
      style={{
        background: `radial-gradient(900px 680px at 50% 40%, ${C.glow}, transparent 70%)`,
      }}
    />
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, transparent 0%, transparent 82%, ${C.vignette} 100%)`,
      }}
    />
  </AbsoluteFill>
);
