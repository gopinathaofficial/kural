import React from "react";
import { Composition } from "remotion";
import {
  DEFAULT_BRAND,
  Footage,
  Reel,
  footageDurationFrames,
  outputSize,
  type FootageProps,
  type ReelProps,
  type TimelineT,
} from "@kural/templates";
import defaultTimeline from "./timeline.generated.json";

// Studio default. Live renders pass `timeline` through inputProps, which overrides this.
const studioTimeline = defaultTimeline as unknown as TimelineT;

const emptyFootage: FootageProps = {
  src: "",
  edl: { media_id: "preview", output: "9x16", words: [], segments: [{ src_in: 0, src_out: 1 }] },
  crop: [{ t: 0, cx: 960, cy: 540, scale: 1 }],
  brand: DEFAULT_BRAND,
  words: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Reel"
        component={Reel}
        durationInFrames={studioTimeline.totalFrames}
        fps={studioTimeline.fps}
        width={studioTimeline.width}
        height={studioTimeline.height}
        defaultProps={{ timeline: studioTimeline } satisfies ReelProps}
        calculateMetadata={({ props }: { props: ReelProps }) => {
          const tl = props.timeline;
          return {
            durationInFrames: Math.max(1, tl?.totalFrames ?? studioTimeline.totalFrames),
            fps: tl?.fps ?? 30,
            width: tl?.width ?? 1080,
            height: tl?.height ?? 1920,
          };
        }}
      />
      <Composition
        id="Footage"
        component={Footage}
        durationInFrames={30}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={emptyFootage}
        calculateMetadata={({ props }: { props: FootageProps }) => {
          const size = outputSize(props.edl?.output ?? "9x16");
          return {
            durationInFrames: footageDurationFrames(props.edl, 30),
            fps: 30,
            width: size.width,
            height: size.height,
          };
        }}
      />
    </>
  );
};
