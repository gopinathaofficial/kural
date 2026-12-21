import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import "./fonts";
import "./brand/fonts";
import { BrandProvider, useBrand } from "./brand/BrandContext";
import { resolveBrand } from "./brand/resolve";
import { isRemoteSrc, sceneAudioSrc, type ReelProps, type TimelineT } from "./timeline";
import { TimelineProvider, useTimeline } from "./timeline-context";
import { applyTheme, C } from "./theme";
import { GridBg } from "./chrome/GridBg";
import { HeaderBar } from "./chrome/HeaderBar";
import { Caption } from "./chrome/Caption";
import { ProgressBar } from "./chrome/ProgressBar";
import { Watermark } from "./chrome/Watermark";
import { IntroSting } from "./chrome/IntroSting";
import { OutroCard } from "./chrome/OutroCard";
import { PATTERNS } from "./patterns";
import { SceneFrame, hasVisual } from "./cinema/SceneFrame";
import { TRANSITION_FRAMES, TransitionOverlay } from "./cinema/TransitionOverlay";
import type { VisualT } from "./cinema/types";

const CHROME_Z = { zIndex: 5 } as const;

function audioSrc(file: string): string {
  return isRemoteSrc(file) ? file : staticFile(file);
}

function withLegacyBrand(timeline: TimelineT, mark: string, handle: string): TimelineT {
  return {
    ...timeline,
    meta: {
      ...timeline.meta,
      brand: mark,
      handle,
    },
  };
}

const ReelInner: React.FC = () => {
  const timeline = useTimeline();
  const { durationInFrames, fps } = useVideoConfig();
  const brand = useBrand();
  applyTheme(
    typeof timeline.meta.theme === "string" ? timeline.meta.theme : "light",
    brand,
    typeof (timeline.meta as { pillar?: string }).pillar === "string"
      ? (timeline.meta as { pillar?: string }).pillar
      : null,
  );

  const introFrames = brand.intro.enabled ? Math.max(1, Math.round(brand.intro.duration_s * fps)) : 0;
  const outroFrames = brand.outro.enabled ? Math.max(1, Math.round(brand.outro.duration_s * fps)) : 0;
  const outroFrom = Math.max(0, durationInFrames - outroFrames);

  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      {introFrames > 0 ? (
        <Sequence name="IntroSting" from={0} durationInFrames={introFrames}>
          <IntroSting />
        </Sequence>
      ) : null}

      <GridBg />
      <ProgressBar />

      <Sequence name="HeaderBar" style={CHROME_Z}>
        <HeaderBar />
      </Sequence>

      <Sequence name="Caption" style={CHROME_Z}>
        <Caption />
      </Sequence>

      <Watermark />

      {/* scenes -> patterns */}
      {timeline.scenes.map((sc) => {
        const Pattern = PATTERNS[sc.type];
        if (!Pattern) return null;
        return (
          <Sequence key={sc.id} name={sc.id} from={sc.fromFrame} durationInFrames={sc.durationInFrames}>
            {hasVisual(sc) ? (
              <SceneFrame scene={sc}>
                <Pattern scene={sc} />
              </SceneFrame>
            ) : (
              <Pattern scene={sc} />
            )}
          </Sequence>
        );
      })}

      {/* cinematic cut overlays, centred on the cut so audio timing never moves */}
      {timeline.scenes.map((sc, i) => {
        const spec = (sc as { visual?: VisualT }).visual?.transitionOut;
        if (!spec || spec.kind === "none" || i === timeline.scenes.length - 1) return null;
        const cut = sc.fromFrame + sc.durationInFrames;
        const from = Math.max(0, cut - TRANSITION_FRAMES / 2);
        return (
          <Sequence key={`tr-${sc.id}`} name={`Cut ${sc.id}`} from={from} durationInFrames={TRANSITION_FRAMES} style={{ zIndex: 8 }}>
            <TransitionOverlay spec={spec} />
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
      {timeline.meta.music ? (
        <Audio
          src={audioSrc(timeline.meta.music)}
          volume={(f) => {
            const t = f / fps;
            const total = durationInFrames / fps;
            const fadeIn = Math.min(1, t / 0.8);
            const fadeOut = Math.min(1, Math.max(0, (total - t) / 1.8));
            return 0.42 * Math.min(fadeIn, fadeOut);
          }}
        />
      ) : null}

      {timeline.meta.sfx ? <Audio src={audioSrc(timeline.meta.sfx)} volume={0.95} /> : null}

      {outroFrames > 0 ? (
        <Sequence name="OutroCard" from={outroFrom} durationInFrames={outroFrames}>
          <OutroCard />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};

export const Reel: React.FC<ReelProps> = ({ timeline }) => {
  const brand = resolveBrand(timeline.meta as TimelineT["meta"] & { brand?: unknown });
  const patched = withLegacyBrand(timeline, brand.mark, brand.handle);
  return (
    <TimelineProvider timeline={patched}>
      <BrandProvider brand={brand}>
        <ReelInner />
      </BrandProvider>
    </TimelineProvider>
  );
};
