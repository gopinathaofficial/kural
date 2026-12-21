import React, { useMemo } from "react";
import { AbsoluteFill, Img, OffthreadVideo, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useLoader } from "@react-three/fiber";
import * as THREE from "three";
import type { SceneT } from "../timeline";
import { cameraAt, cameraTransform } from "./camera";
import { LOOK_FILTER } from "./Grade";
import type { BackdropT, CameraMoveT } from "./types";

export const assetSrc = (src: string): string => (/^(https?:|data:|blob:)/.test(src) ? src : staticFile(src));

const GRADIENTS: Record<string, string> = {
  none: "linear-gradient(180deg,#0a1020,#050810)",
  film: "linear-gradient(180deg,#101a33,#05070f)",
  sepia: "linear-gradient(180deg,#2a1d10,#0c0805)",
  cool: "linear-gradient(180deg,#0b1f3a,#04080f)",
  dusk: "linear-gradient(180deg,#2b1646 0%,#7a2e5c 55%,#0a0612 100%)",
};

const VERT = `
varying vec2 vUv;
uniform sampler2D uDepth;
uniform float uDepthStrength;
void main() {
  vUv = uv;
  float d = texture2D(uDepth, uv).r;
  vec3 p = position;
  p.z += (d - 0.5) * uDepthStrength;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
}`;
const FRAG = `
varying vec2 vUv;
uniform sampler2D uMap;
uniform sampler2D uDepth;
uniform vec2 uOffset;
void main() {
  float d = texture2D(uDepth, vUv).r;
  vec2 uv = vUv + uOffset * (d - 0.5);
  gl_FragColor = texture2D(uMap, clamp(uv, 0.001, 0.999));
}`;

const ParallaxPlane: React.FC<{ src: string; depth: string; scene: SceneT; moves?: CameraMoveT[] }> = ({
  src,
  depth,
  scene,
  moves,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const [map, depthMap] = useLoader(THREE.TextureLoader, [assetSrc(src), assetSrc(depth)]);
  const cam = cameraAt(moves, scene, t, scene.duration);
  const uniforms = useMemo(
    () => ({
      uMap: { value: map },
      uDepth: { value: depthMap },
      uOffset: { value: new THREE.Vector2() },
      uDepthStrength: { value: 0.6 },
    }),
    [map, depthMap],
  );
  uniforms.uOffset.value.set(Math.sin(t * 0.6) * 0.012 + cam.x * 0.0002, Math.cos(t * 0.45) * 0.008 + cam.y * 0.0002);
  const s = cam.scale * 1.12;
  return (
    <mesh scale={[s, s, 1]}>
      <planeGeometry args={[2.25, 4, 64, 114]} />
      <shaderMaterial uniforms={uniforms} vertexShader={VERT} fragmentShader={FRAG} />
    </mesh>
  );
};

/** Ken Burns image; with `matte`, the subject drifts faster than the plate (cutout parallax). */
const FlatImage: React.FC<{ b: BackdropT; scene: SceneT; moves?: CameraMoveT[] }> = ({ b, scene, moves }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const cam = cameraAt(moves, scene, t, scene.duration);
  const filter = LOOK_FILTER[b.grade ?? "none"];
  const cover: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover" };
  const blur = cam.blur * 14;
  if (b.treatment === "cutout" && b.matte && b.src) {
    const bg = { ...cam, scale: 1 + (cam.scale - 1) * 0.6 + 0.05, x: cam.x * 0.5 };
    const fg = { ...cam, scale: 1 + (cam.scale - 1) * 1.4 + 0.05, x: cam.x * 1.6 };
    return (
      <AbsoluteFill style={{ filter }}>
        <AbsoluteFill style={{ transform: cameraTransform(bg), filter: `blur(${6 + blur}px) brightness(0.7)` }}>
          <Img src={assetSrc(b.src)} style={cover} />
        </AbsoluteFill>
        <AbsoluteFill style={{ transform: cameraTransform(fg) }}>
          <Img src={assetSrc(b.matte)} style={cover} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ filter, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: cameraTransform({ ...cam, scale: cam.scale * 1.08 }), filter: blur ? `blur(${blur}px)` : undefined }}>
        <Img src={assetSrc(b.src!)} style={cover} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const AURORA: Record<string, [string, string, string]> = {
  none: ["#2a4bd7", "#7a3cff", "#10b3c9"],
  film: ["#2a4bd7", "#7a3cff", "#10b3c9"],
  sepia: ["#b8742a", "#7a3a1c", "#d9a441"],
  cool: ["#1f7ae0", "#13b7c9", "#5a4bd7"],
  dusk: ["#ff5c8a", "#7a3cff", "#ff9a4d"],
};

/** Slow drifting colour blobs, a soft grid and floating specks: a moving background that never needs a photo. */
const Aurora: React.FC<{ grade: string }> = ({ grade }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const [a, b, c] = AURORA[grade] ?? AURORA.none;
  const blob = (color: string, cx: number, cy: number, r: number, ph: number, op: string) => {
    const x = cx + Math.sin(t * 0.35 + ph) * 18;
    const y = cy + Math.cos(t * 0.28 + ph * 1.7) * 12;
    return `radial-gradient(circle at ${x}% ${y}%, ${color}${op} 0%, transparent ${r}%)`;
  };
  const specks = Array.from({ length: 28 }, (_, i) => {
    const sx = (i * 37.7) % 100;
    const speed = 0.8 + ((i * 13) % 7) * 0.25;
    const sy = (100 - ((i * 23 + t * speed * 4) % 110) + 110) % 110 - 5;
    return { sx, sy, r: 2 + (i % 4), o: 0.12 + (i % 5) * 0.05 };
  });
  return (
    <AbsoluteFill style={{ background: "#06080f" }}>
      <AbsoluteFill
        style={{
          background: [blob(a, 25, 28, 55, 0, "99"), blob(b, 78, 55, 60, 2, "88"), blob(c, 40, 85, 55, 4, "77")].join(","),
        }}
      />
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.05) 1px, transparent 1px)",
          backgroundSize: "90px 90px",
          backgroundPosition: `${(t * 12) % 90}px ${(t * 20) % 90}px`,
          maskImage: "radial-gradient(circle at 50% 45%, black 10%, transparent 70%)",
          WebkitMaskImage: "radial-gradient(circle at 50% 45%, black 10%, transparent 70%)",
        }}
      />
      <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: "absolute", inset: 0 }}>
        {specks.map((p, i) => (
          <ellipse key={i} cx={p.sx} cy={p.sy} rx={p.r * 0.06} ry={p.r * 0.034} fill="#fff" opacity={p.o} />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

export const Backdrop: React.FC<{ backdrop?: BackdropT; scene: SceneT; moves?: CameraMoveT[] }> = ({
  backdrop,
  scene,
  moves,
}) => {
  const grade = backdrop?.grade ?? "none";
  const gradient = <Aurora grade={grade} />;
  if (!backdrop || backdrop.kind === "none" || backdrop.kind === "gradient" || !backdrop.src) return gradient;
  if (backdrop.kind === "clip") {
    return (
      <AbsoluteFill style={{ filter: LOOK_FILTER[grade] }}>
        {gradient}
        {/* positioned wrapper: an unpositioned video would paint underneath the (absolute) aurora */}
        <AbsoluteFill>
          <OffthreadVideo src={assetSrc(backdrop.src)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }
  if (backdrop.treatment === "parallax" && backdrop.depth) {
    return (
      <AbsoluteFill style={{ filter: LOOK_FILTER[grade] }}>
        {gradient}
        <ThreeCanvas width={1080} height={1920} camera={{ fov: 50, position: [0, 0, 3.2], near: 0.1, far: 20 }}>
          <ParallaxPlane src={backdrop.src} depth={backdrop.depth} scene={scene} moves={moves} />
        </ThreeCanvas>
      </AbsoluteFill>
    );
  }
  return (
    <>
      {gradient}
      <FlatImage b={backdrop} scene={scene} moves={moves} />
    </>
  );
};
