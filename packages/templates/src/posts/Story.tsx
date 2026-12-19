import React from "react";
import { AbsoluteFill } from "remotion";
import { Slide } from "./Slide";
import type { StoryProps } from "./types";

export const Story: React.FC<StoryProps> = (props) => {
  return (
    <AbsoluteFill style={{ background: "#111827" }}>
      <div style={{ position: "absolute", top: 285, left: 0, right: 0, height: 1350 }}>
        <Slide {...props} />
      </div>
    </AbsoluteFill>
  );
};
