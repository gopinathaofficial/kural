import React from "react";
import { Composition } from "remotion";
import {
  ImagePost,
  Reel,
  Slide,
  Story,
  Thumbnail,
  XCard,
  type ImagePostProps,
  type ReelProps,
  type SlideProps,
  type ThumbnailProps,
  type TimelineT,
} from "@kural/templates";
import defaultTimeline from "./timeline.generated.json";

// Studio default. Live renders pass `timeline` through inputProps, which overrides this.
const studioTimeline = defaultTimeline as unknown as TimelineT;

const defaultSlide: SlideProps = {
  slide: { kind: "cover", title: "Hash maps hide collisions", body: "Two keys can share one bucket.", alt: "cover" },
  index: 0,
  total: 8,
};

const defaultThumb: ThumbnailProps = {
  variant: { hook_text: "Keys collide", layout: "big_text" },
  format: "youtube",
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
      {/* --- ws:E --- */}
      <Composition
        id="Slide"
        component={Slide}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1350}
        defaultProps={defaultSlide}
      />
      <Composition
        id="ImagePost"
        component={ImagePost}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1350}
        defaultProps={{ ...defaultSlide, template: "code_card", size: "1080x1350" } satisfies ImagePostProps}
        calculateMetadata={({ props }: { props: ImagePostProps }) => ({
          width: props.size === "1080x1080" ? 1080 : 1080,
          height: props.size === "1080x1080" ? 1080 : 1350,
          durationInFrames: 1,
          fps: 30,
        })}
      />
      <Composition
        id="XCard"
        component={XCard}
        durationInFrames={1}
        fps={30}
        width={1600}
        height={900}
        defaultProps={defaultSlide}
      />
      <Composition
        id="Thumbnail"
        component={Thumbnail}
        durationInFrames={1}
        fps={30}
        width={1280}
        height={720}
        defaultProps={defaultThumb}
        calculateMetadata={({ props }: { props: ThumbnailProps }) => ({
          width: props.format === "shorts" ? 1080 : 1280,
          height: props.format === "shorts" ? 1920 : 720,
          durationInFrames: 1,
          fps: 30,
        })}
      />
      <Composition
        id="Story"
        component={Story}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultSlide}
      />
      {/* --- end ws:E --- */}
    </>
  );
};
