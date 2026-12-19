import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import "./template/fonts";
import { isRemoteSrc, sceneAudioSrc, type ReelProps } from "./template/timeline";
import { TimelineProvider, useTimeline } from "./template/timeline-context";
import { applyTheme, C } from "./template/theme";
import { GridBg } from "./template/chrome/GridBg";
import { HeaderBar } from "./template/chrome/HeaderBar";
import { Caption } from "./template/chrome/Caption";
import { ProgressBar } from "./template/chrome/ProgressBar";
import { PATTERNS } from "./template/patterns";

function audioSrc(file: string): string {
  return isRemoteSrc(file) ? file : staticFile(file);
}

const ReelInner: React.FC = () => {
  const timeline = useTimeline();
  const { durationInFrames, fps } = useVideoConfig();
  applyTheme(typeof timeline.meta.theme === "string" ? timeline.meta.theme : "light");

  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <GridBg />
      <ProgressBar />

      <Sequence name="HeaderBar">
        <HeaderBar />
      </Sequence>

      <Sequence name="Caption">
        <Caption />
      </Sequence>

      {/* scenes -> patterns */}
      {timeline.scenes.map((sc) => {
        const Pattern = PATTERNS[sc.type];
        if (!Pattern) return null;
        return (
          <Sequence key={sc.id} name={sc.id} from={sc.fromFrame} durationInFrames={sc.durationInFrames}>
            <Pattern scene={sc} />
          </Sequence>
        );
      })}

      {/* voiceover */}
      {timeline.scenes
        .map((sc) => ({ sc, src: sceneAudioSrc(sc) }))
        .filter((row) => row.src)
        .map(({ sc, src }) => (
          <Sequence key={`vo-${sc.id}`} name={`VO ${sc.id}`} from={sc.fromFrame} durationInFrames={sc.durationInFrames} layout="none">
            <Audio src={audioSrc(src!)} />
          </Sequence>
        ))}

      {/* background music bed (synthesized, original) */}
      <Audio
        src={audioSrc(timeline.meta.music)}
        volume={(f) => {
          const t = f / fps;
          const total = durationInFrames / fps;
          const fadeIn = Math.min(1, t / 0.8);
          const fadeOut = Math.min(1, Math.max(0, (total - t) / 1.8));
          return 0.5 * Math.min(fadeIn, fadeOut);
        }}
      />
    </AbsoluteFill>
  );
};

export const Reel: React.FC<ReelProps> = ({ timeline }) => (
  <TimelineProvider timeline={timeline}>
    <ReelInner />
  </TimelineProvider>
);
