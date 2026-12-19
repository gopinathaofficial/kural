import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { C } from "../theme";
import { useTimeline } from "../timeline-context";

/** Thin progress line across the very top of the frame. */
export const ProgressBar: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const timeline = useTimeline();
  const progress = Math.min(1, Math.max(0, t / timeline.totalSeconds));

  return (
    <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 5, background: "rgba(17,24,39,0.06)" }}>
      <div style={{ width: `${progress * 100}%`, height: "100%", background: C.primary, borderRadius: "0 3px 3px 0" }} />
    </div>
  );
};
