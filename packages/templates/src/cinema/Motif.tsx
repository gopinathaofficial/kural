import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, cancelRender, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Lottie, type LottieAnimationData } from "@remotion/lottie";
import type { SceneT } from "../timeline";
import { assetSrc } from "./Backdrop";
import { resolveAnchor } from "./camera";
import { BarsGraphic, CounterGraphic, CurveGraphic, H as GH, SlidersGraphic, W as GW } from "./Graphics";
import type { MotifT } from "./types";

const cache = new Map<string, Promise<LottieAnimationData>>();

const load = (icon: string): Promise<LottieAnimationData> => {
  let p = cache.get(icon);
  if (!p) {
    p = fetch(staticFile(`lottie/${icon}.json`)).then((r) => {
      if (!r.ok) throw new Error(`lottie icon not found: ${icon}`);
      return r.json();
    });
    cache.set(icon, p);
  }
  return p;
};

const hex = (c: string): [number, number, number] => {
  const m = /^#?([0-9a-f]{6})$/i.exec(c.trim());
  const n = m ? parseInt(m[1], 16) : 0xffffff;
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
};

/** Paint every stroke and fill of a Lottie document one colour. Works on static and keyframed colours. */
export function recolor(data: LottieAnimationData, color: string): LottieAnimationData {
  const [r, g, b] = hex(color);
  const walk = (node: unknown): void => {
    if (Array.isArray(node)) return node.forEach(walk);
    if (!node || typeof node !== "object") return;
    const o = node as Record<string, unknown>;
    if ((o.ty === "st" || o.ty === "fl") && o.c && typeof o.c === "object") {
      const c = o.c as { a?: number; k?: unknown };
      if (Array.isArray(c.k) && typeof c.k[0] === "number") {
        c.k = [r, g, b, 1];
      } else if (Array.isArray(c.k)) {
        for (const kf of c.k as Array<{ s?: number[]; e?: number[] }>) {
          if (kf.s) kf.s = [r, g, b, 1];
          if (kf.e) kf.e = [r, g, b, 1];
        }
      }
    }
    Object.values(o).forEach(walk);
  };
  const copy = JSON.parse(JSON.stringify(data));
  walk(copy);
  return copy;
}

/** A free MIT-licensed animated icon that pops in on a spoken word, floats, then leaves. */
export const Motif: React.FC<{ scene: SceneT; motif: MotifT }> = ({ scene, motif }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isIcon = (motif.kind ?? "icon") === "icon" && !!motif.icon;
  // kind "lottie": a full-colour custom animation (public/lottie/<id>.json), played once from its start, never recoloured
  const isLottie = motif.kind === "lottie" && !!motif.icon;
  const needsData = isIcon || isLottie;
  const [handle] = useState(() => (needsData ? delayRender(`lottie ${motif.icon}`) : null));
  const [raw, setRaw] = useState<LottieAnimationData | null>(null);
  useEffect(() => {
    if (!needsData || handle === null) return;
    load(motif.icon!)
      .then((d) => {
        setRaw(d);
        continueRender(handle);
      })
      .catch((e) => cancelRender(e));
  }, [motif.icon, handle, needsData]);
  const data = useMemo(() => (raw ? (isLottie ? raw : recolor(raw, motif.color ?? "#ffffff")) : null), [raw, motif.color, isLottie]);

  const from = resolveAnchor(motif.at, scene, 0.3);
  const isClip = motif.kind === "clip" && !!motif.src;
  const dur = motif.dur ?? (isClip || isLottie ? Math.max(1, scene.duration - from - 0.2) : 2.6);
  const f0 = Math.round(from * fps);
  const local = frame - f0;
  if ((needsData && !data) || local < 0 || local > dur * fps + 10) return null;
  const pop = spring({ frame: local, fps, config: { damping: 11, stiffness: 150, mass: 0.8 } });
  const out = interpolate(local, [dur * fps - 8, dur * fps], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  if (isLottie && data) return <LottieCard motif={motif} data={data} local={local} fps={fps} f0={f0} pop={pop} out={out} />;
  if (isClip) return <ClipCard motif={motif} local={local} fps={fps} f0={f0} pop={pop} out={out} />;
  if (!isIcon) {
    const t = local / fps;
    const Graphic = { curve: CurveGraphic, sliders: SlidersGraphic, bars: BarsGraphic, counter: CounterGraphic }[motif.kind as "curve"];
    if (!Graphic) return null;
    const k = motif.kind === "counter" ? 0.86 : 0.94;
    return (
      <AbsoluteFill style={{ pointerEvents: "none" }} data-qa="motif">
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: `${(motif.y ?? 0.46) * 100}%`,
            width: GW,
            height: GH,
            marginLeft: -GW / 2,
            marginTop: -GH / 2,
            transform: `scale(${k * (0.86 + 0.14 * pop)}) translateY(${(1 - pop) * 40}px)`,
            opacity: Math.min(1, pop * 1.5) * out,
            borderRadius: 40,
            background: "linear-gradient(160deg, rgba(14,20,48,0.82), rgba(6,9,22,0.78))",
            border: "2px solid rgba(255,255,255,0.18)",
            boxShadow: "0 24px 80px rgba(0,0,0,0.55), inset 0 0 60px rgba(120,150,255,0.07)",
            overflow: "hidden",
          }}
        >
          <Graphic t={t} value={motif.value} label={motif.label} />
        </div>
      </AbsoluteFill>
    );
  }
  const size = motif.size ?? 300;
  const bob = Math.sin(local / fps * 2.2) * 10;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }} data-qa="motif">
      <div
        style={{
          position: "absolute",
          left: `${(motif.x ?? 0.5) * 100}%`,
          top: `${(motif.y ?? 0.5) * 100}%`,
          width: size,
          height: size,
          marginLeft: -size / 2,
          marginTop: -size / 2,
          transform: `translateY(${bob}px) scale(${0.4 + 0.6 * pop}) rotate(${(1 - pop) * -12}deg)`,
          opacity: Math.min(1, pop * 1.5) * out,
          borderRadius: "50%",
          background: "radial-gradient(circle at 50% 40%, rgba(255,255,255,0.16), rgba(255,255,255,0.04) 70%)",
          border: `3px solid ${(motif.color ?? "#ffffff")}66`,
          boxShadow: `0 12px 60px rgba(0,0,0,0.45), 0 0 ${Math.round(size * 0.35)}px ${(motif.color ?? "#ffffff")}44, inset 0 0 40px rgba(255,255,255,0.06)`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <div style={{ width: size * 0.66, height: size * 0.66 }}>
          <Lottie animationData={data!} loop playbackRate={1} style={{ width: "100%", height: "100%" }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** A custom full-colour Lottie (made with Lottie Creator) floating over the scene: springs in, plays once, fades out. */
const LottieCard: React.FC<{ motif: MotifT; data: LottieAnimationData; local: number; fps: number; f0: number; pop: number; out: number }> = ({ motif, data, local, fps, f0, pop, out }) => {
  const w = motif.size ?? 900;
  const d = data as unknown as { w?: number; h?: number };
  const h = Math.round(w * ((d.h ?? 1) / (d.w ?? 1)));
  const bob = Math.sin((local / fps) * 1.6) * 6;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }} data-qa="motif">
      <div
        style={{
          position: "absolute",
          left: `${(motif.x ?? 0.5) * 100}%`,
          top: `${(motif.y ?? 0.45) * 100}%`,
          width: w,
          height: h,
          marginLeft: -w / 2,
          marginTop: -h / 2,
          transform: `translateY(${bob + (1 - pop) * 50}px) scale(${0.9 + 0.1 * pop})`,
          opacity: Math.min(1, pop * 1.6) * out,
          filter: "drop-shadow(0 18px 50px rgba(0,0,0,0.45))",
        }}
      >
        <Sequence from={f0} layout="none">
          <Lottie animationData={data} loop={false} style={{ width: "100%", height: "100%" }} />
        </Sequence>
      </div>
    </AbsoluteFill>
  );
};

const ASPECT_H: Record<string, number> = { "4:3": 3 / 4, "16:9": 9 / 16, "1:1": 1 };

/**
 * A glass "diagram card" that plays a video (a Manim render, an explainer-video clip) over the scene's world.
 * It springs in with a slight 3D tilt, drifts while it plays, and fades out at the end.
 */
const ClipCard: React.FC<{ motif: MotifT; local: number; fps: number; f0: number; pop: number; out: number }> = ({ motif, local, fps, f0, pop, out }) => {
  const w = motif.width ?? 1000;
  const h = Math.round(w * (ASPECT_H[motif.aspect ?? "4:3"] ?? 0.75));
  const t = local / fps;
  const tiltIn = (1 - pop) * 24;
  const rotY = Math.sin(t * 0.7) * 2.2;
  const rotX = Math.cos(t * 0.5) * 1.4 + tiltIn;
  const bob = Math.sin(t * 1.4) * 6;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", perspective: 1800 }} data-qa="motif">
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: `${(motif.y ?? 0.42) * 100}%`,
          width: w,
          height: h,
          marginLeft: -w / 2,
          marginTop: -h / 2,
          transform: `translateY(${bob + (1 - pop) * 60}px) rotateX(${rotX}deg) rotateY(${rotY}deg) scale(${0.88 + 0.12 * pop})`,
          opacity: Math.min(1, pop * 1.6) * out,
          borderRadius: 36,
          overflow: "hidden",
          background: "#06080f",
          border: "2px solid rgba(255,255,255,0.22)",
          boxShadow: "0 40px 120px rgba(0,0,0,0.65), 0 0 90px rgba(90,120,255,0.22)",
        }}
      >
        <Sequence from={f0} layout="none">
          <AbsoluteFill>
            <OffthreadVideo src={assetSrc(motif.src!)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </AbsoluteFill>
        </Sequence>
        <AbsoluteFill style={{ boxShadow: "inset 0 0 70px rgba(0,0,0,0.5)", borderRadius: 36 }} />
      </div>
    </AbsoluteFill>
  );
};
