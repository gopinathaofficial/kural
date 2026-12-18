import React from "react";
import { AbsoluteFill } from "remotion";
import { C } from "../theme";

/** Light "blueprint" grid — the calm, diagram-friendly canvas every scene sits on. */
export const GridBg: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: C.bg }}>
    <AbsoluteFill
      style={{
        backgroundImage:
          "linear-gradient(rgba(17,24,39,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(17,24,39,0.035) 1px, transparent 1px)",
        backgroundSize: "60px 60px",
        backgroundPosition: "center center",
      }}
    />
    <AbsoluteFill
      style={{
        background: "radial-gradient(900px 680px at 50% 40%, rgba(46,91,255,0.055), transparent 70%)",
      }}
    />
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0) 82%, rgba(17,24,39,0.05) 100%)",
      }}
    />
  </AbsoluteFill>
);
