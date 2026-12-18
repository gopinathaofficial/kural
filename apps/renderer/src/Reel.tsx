import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import "./template/fonts";
import { TL } from "./template/timeline";
import { GridBg } from "./template/chrome/GridBg";
import { HeaderBar } from "./template/chrome/HeaderBar";
import { Caption } from "./template/chrome/Caption";
import { ProgressBar } from "./template/chrome/ProgressBar";
import { PATTERNS } from "./template/patterns";

export const Reel: React.FC = () => {
  const { durationInFrames, fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: "#F6F7F9" }}>
      <GridBg />
      <ProgressBar />

      <Sequence name="HeaderBar">
        <HeaderBar />
      </Sequence>

      <Sequence name="Caption">
        <Caption />
      </Sequence>

      {/* scenes -> patterns */}
      {TL.scenes.map((sc) => {
        const Pattern = PATTERNS[sc.type];
        if (!Pattern) return null;
        return (
          <Sequence key={sc.id} name={sc.id} from={sc.fromFrame} durationInFrames={sc.durationInFrames}>
            <Pattern scene={sc} />
          </Sequence>
        );
      })}

      {/* voiceover */}
      {TL.scenes
        .filter((sc) => sc.file)
        .map((sc) => (
          <Sequence key={`vo-${sc.id}`} name={`VO ${sc.id}`} from={sc.fromFrame} durationInFrames={sc.durationInFrames} layout="none">
            <Audio src={staticFile(sc.file!)} />
          </Sequence>
        ))}

      {/* background music bed (synthesized, original) */}
      <Audio
        src={staticFile(TL.meta.music)}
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
