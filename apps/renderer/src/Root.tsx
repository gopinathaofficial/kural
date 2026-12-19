import React from "react";
import { Composition } from "remotion";
import { Reel } from "./Reel";
import type { ReelProps, TimelineT } from "./template/timeline";
import defaultTimeline from "./template/timeline.generated.json";

// Studio default. Live renders pass `timeline` through inputProps, which overrides this.
const studioTimeline = defaultTimeline as unknown as TimelineT;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Reel"
      component={Reel}
      durationInFrames={studioTimeline.totalFrames}
      fps={studioTimeline.fps}
      width={studioTimeline.width}
      height={studioTimeline.height}
      defaultProps={{ timeline: studioTimeline } satisfies ReelProps}
      calculateMetadata={({ props }) => {
        const tl = props.timeline;
        return {
          durationInFrames: Math.max(1, tl?.totalFrames ?? studioTimeline.totalFrames),
          fps: tl?.fps ?? 30,
          width: tl?.width ?? 1080,
          height: tl?.height ?? 1920,
        };
      }}
    />
  );
};
