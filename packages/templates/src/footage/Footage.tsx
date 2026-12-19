import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { DEFAULT_BRAND } from "../brand/types";
import { PATTERNS } from "../patterns";
import type { SceneT } from "../timeline";
import { edlDuration, outputSize, remapWords } from "./remap";
import type { CropKey, FootageProps } from "./types";

function lerpCrop(keys: CropKey[], t: number): CropKey {
  if (!keys.length) return { t, cx: 960, cy: 540, scale: 1 };
  if (t <= keys[0].t) return keys[0];
  const last = keys[keys.length - 1];
  if (t >= last.t) return last;
  const nextIndex = keys.findIndex((key) => key.t >= t);
  const b = keys[nextIndex];
  const a = keys[Math.max(0, nextIndex - 1)];
  const span = Math.max(1e-3, b.t - a.t);
  const u = (t - a.t) / span;
  return {
    t,
    cx: a.cx + (b.cx - a.cx) * u,
    cy: a.cy + (b.cy - a.cy) * u,
    scale: a.scale + (b.scale - a.scale) * u,
  };
}

const CaptionBar: React.FC<{ words: FootageProps["words"] }> = ({ words }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const active = words.filter((word) => t >= word.start && t < word.end + 0.15);
  if (!active.length) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: 48,
        right: 48,
        bottom: 160,
        textAlign: "center",
        color: "white",
        fontSize: 42,
        fontWeight: 700,
        textShadow: "0 2px 12px rgba(0,0,0,0.7)",
      }}
    >
      {active.map((word) => word.w).join(" ")}
    </div>
  );
};

export const Footage: React.FC<FootageProps> = ({ src, edl, crop, brand, words }) => {
  const { fps, width, height } = useVideoConfig();
  const kit = brand ?? DEFAULT_BRAND;
  const remapped = words?.length ? words : remapWords(edl);
  const size = outputSize(edl.output);
  let cursor = 0;
  const overlays = edl.segments.flatMap((segment) => segment.overlays ?? []);

  return (
    <AbsoluteFill style={{ backgroundColor: "#05070c" }}>
      {edl.segments.map((segment, index) => {
        const duration = Math.max(0.04, segment.src_out - segment.src_in);
        const from = Math.round(cursor * fps);
        const durationInFrames = Math.max(1, Math.round(duration * fps));
        const startFrom = Math.round(segment.src_in * fps);
        const endAt = Math.round(segment.src_out * fps);
        const localT = cursor;
        cursor += duration;
        return (
          <Sequence key={`${segment.src_in}-${index}`} from={from} durationInFrames={durationInFrames}>
            <SegmentVideo
              src={src}
              startFrom={startFrom}
              endAt={endAt}
              cropKeys={crop}
              sourceTime={segment.src_in}
              zoom={segment.zoom ?? 1}
              cropMode={segment.crop ?? "auto"}
              width={width || size.width}
              height={height || size.height}
              localT={localT}
            />
          </Sequence>
        );
      })}

      {overlays.map((overlay, index) => {
        const from = Math.round(overlay.start * fps);
        const durationInFrames = Math.max(1, Math.round((overlay.end - overlay.start) * fps));
        if (overlay.kind === "lower_third") {
          return (
            <Sequence key={`lt-${index}`} from={from} durationInFrames={durationInFrames}>
              <div
                style={{
                  position: "absolute",
                  left: 48,
                  bottom: 280,
                  background: "rgba(8,12,20,0.78)",
                  color: "white",
                  padding: "16px 22px",
                  borderRadius: 12,
                  fontSize: 28,
                }}
              >
                {overlay.text || `${kit.name} · ${kit.handle}`}
              </div>
            </Sequence>
          );
        }
        if (overlay.kind === "pattern" && overlay.scene) {
          const type = String(overlay.scene.type ?? "");
          const Pattern = PATTERNS[type];
          if (!Pattern) return null;
          const scene = {
            id: String(overlay.scene.id ?? `ov-${index}`),
            type,
            start: overlay.start,
            duration: overlay.end - overlay.start,
            fromFrame: from,
            durationInFrames,
            words: [],
            ...overlay.scene,
          } as SceneT;
          return (
            <Sequence key={`pat-${index}`} from={from} durationInFrames={durationInFrames}>
              <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: "55%", overflow: "hidden" }}>
                <Pattern scene={scene} />
              </div>
            </Sequence>
          );
        }
        return null;
      })}

      {edl.captions !== false ? <CaptionBar words={remapped} /> : null}

      {kit.watermark?.enabled ? (
        <div
          style={{
            position: "absolute",
            right: 36,
            bottom: 36,
            opacity: kit.watermark.opacity,
            color: "white",
            fontWeight: 800,
            fontSize: 28,
          }}
        >
          {kit.mark}
        </div>
      ) : null}

      {edl.intro !== false && kit.intro?.enabled ? (
        <Sequence from={0} durationInFrames={Math.round((kit.intro.duration_s || 0.8) * fps)}>
          <AbsoluteFill style={{ background: kit.colors.bg, alignItems: "center", justifyContent: "center" }}>
            <div style={{ fontSize: 72, fontWeight: 800 }}>{kit.mark}</div>
          </AbsoluteFill>
        </Sequence>
      ) : null}

      {edl.outro !== false && kit.outro?.enabled ? (
        <Sequence
          from={Math.max(0, Math.round((edlDuration(edl) - (kit.outro.duration_s || 1.2)) * fps))}
          durationInFrames={Math.round((kit.outro.duration_s || 1.2) * fps)}
        >
          <AbsoluteFill style={{ background: kit.colors.ink, alignItems: "center", justifyContent: "center" }}>
            <div style={{ color: "white", fontSize: 48 }}>{kit.handle}</div>
          </AbsoluteFill>
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};

const SegmentVideo: React.FC<{
  src: string;
  startFrom: number;
  endAt: number;
  cropKeys: CropKey[];
  sourceTime: number;
  zoom: number;
  cropMode: "auto" | "center" | "none";
  width: number;
  height: number;
  localT: number;
}> = ({ src, startFrom, endAt, cropKeys, sourceTime, zoom, cropMode, width, height }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = sourceTime + frame / fps;
  const key = cropMode === "none" ? { t, cx: 960, cy: 540, scale: 1 } : lerpCrop(cropKeys, t);
  const cx = cropMode === "center" ? 960 : key.cx;
  const cy = cropMode === "center" ? 540 : key.cy;
  const scale = (cropMode === "none" ? 1 : key.scale) * zoom;
  const tx = width / 2 - cx * scale;
  const ty = height / 2 - cy * scale;
  const fade = interpolate(frame, [0, 2], [0.92, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ overflow: "hidden", opacity: fade }}>
      <div
        style={{
          position: "absolute",
          width: 1920,
          height: 1080,
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
          transformOrigin: "top left",
        }}
      >
        <OffthreadVideo src={src} startFrom={startFrom} endAt={endAt} />
      </div>
    </AbsoluteFill>
  );
};

export const footageDurationFrames = (edl: FootageProps["edl"], fps = 30): number =>
  Math.max(1, Math.round(edlDuration(edl) * fps));
