import React, { useLayoutEffect } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { cameraAt, resolveAnchor, type CameraState } from "../cinema/camera";
import type { CameraMoveT } from "../cinema/types";
import type { SceneT } from "../timeline";
import { Dust, Environment, PALETTES, Post, Sky, type Palette } from "./look";

export const num = (v: unknown, d: number, lo: number, hi: number): number => {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d;
};

export { seeded } from "./random";

const Rig: React.FC<{ pos: THREE.Vector3; look: THREE.Vector3; fov: number }> = ({ pos, look, fov }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  useLayoutEffect(() => {
    camera.position.copy(pos);
    camera.fov = fov;
    camera.updateProjectionMatrix();
    camera.lookAt(look);
  });
  return null;
};

export type StageFrame = { t: number; cam: CameraState; at: (a: number | string | undefined, d?: number) => number };

/**
 * Shared deterministic 3D stage: lights, fog, word-anchored camera. `children` is a
 * function of the frame so kits never need useFrame.
 */
export const Stage: React.FC<{
  scene: SceneT;
  moves?: CameraMoveT[];
  /** Base orbit radius, height and look-at target. */
  radius?: number;
  height?: number;
  target?: [number, number, number];
  fov?: number;
  bg?: string;
  palette?: keyof typeof PALETTES;
  /** Optional per-frame camera override, e.g. a dolly down a corridor. */
  rig?: (f: StageFrame) => { pos: [number, number, number]; look: [number, number, number] } | null;
  children: (f: StageFrame) => React.ReactNode;
}> = ({ scene, moves, radius = 12, height = 4, target = [0, 0, 0], fov = 55, palette: paletteName = "night", rig, children }) => {
  const palette: Palette = PALETTES[paletteName];
  const Inner: React.FC = () => {
    const frame = useCurrentFrame();
    const { fps } = useVideoConfig();
    const t = frame / fps;
    const cam = cameraAt(moves, scene, t, scene.duration);
    const f: StageFrame = { t, cam, at: (a, d = 0) => resolveAnchor(a, scene, d) };
    const ang = cam.orbit + Math.sin(t * 0.25) * 0.14;
    const r = radius / cam.scale;
    const custom = rig?.(f);
    const pos = custom
      ? new THREE.Vector3(...custom.pos)
      : new THREE.Vector3(Math.sin(ang) * r, height + cam.crane, Math.cos(ang) * r);
    const look = custom ? new THREE.Vector3(...custom.look) : new THREE.Vector3(...target);
    return (
      <>
        <Rig pos={pos} look={look} fov={fov * cam.fov} />
        <color attach="background" args={[palette.sky[1]]} />
        <fog attach="fog" args={[palette.fog, radius * 1.4, radius * 3.4]} />
        <Environment palette={palette} />
        <Sky palette={palette} />
        <ambientLight intensity={0.25} />
        <directionalLight position={[5, 9, 4]} intensity={2.2} color={palette.key} />
        <pointLight position={[-7, 3, -5]} intensity={60} color={palette.rim} />
        <Dust t={t} palette={palette} />
        {children(f)}
        <Post palette={palette} focus={pos.distanceTo(look)} rack={cam.blur} />
      </>
    );
  };
  return (
    <ThreeCanvas width={1080} height={1920} camera={{ fov, position: [0, height, radius], near: 0.1, far: 120 }}>
      <Inner />
    </ThreeCanvas>
  );
};

export const smooth = (p: number): number => {
  const k = Math.max(0, Math.min(1, p));
  return k * k * (3 - 2 * k);
};
