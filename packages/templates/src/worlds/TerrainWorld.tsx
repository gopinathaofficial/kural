import React, { useLayoutEffect, useMemo } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { cameraAt, resolveAnchor } from "../cinema/camera";
import type { CameraMoveT, WorldT } from "../cinema/types";
import type { SceneT } from "../timeline";
import { Dust, Environment, PALETTES, Post, Sky } from "./look";
import { EXTENT, SURFACES, descentPath, sampleAlong, surfaceHeight, type SurfaceName } from "./terrainMath";

const num = (v: unknown, d: number, lo: number, hi: number) => {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d;
};

export type TerrainParams = {
  surface: SurfaceName;
  ball: boolean;
  steps: number;
  lr: number;
  startX: number;
  startZ: number;
  descentAt: number | string;
  descentDur: number;
};

export function terrainParams(p: Record<string, unknown> | undefined): TerrainParams {
  const raw = p ?? {};
  const surface = SURFACES.includes(raw.surface as SurfaceName) ? (raw.surface as SurfaceName) : "bowl";
  return {
    surface,
    ball: raw.ball !== false,
    steps: num(raw.steps, 6, 1, 60),
    lr: num(raw.lr, 0.9, 0.01, 6),
    startX: num(raw.startX, -3.6, -EXTENT, EXTENT),
    startZ: num(raw.startZ, -1.2, -EXTENT, EXTENT),
    descentAt: typeof raw.descentAt === "string" ? raw.descentAt : num(raw.descentAt, 0.6, 0, 600),
    descentDur: num(raw.descentDur, 4, 0.2, 600),
  };
}

const CameraSync: React.FC<{ pos: THREE.Vector3; look: THREE.Vector3; fov: number }> = ({ pos, look, fov }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  useLayoutEffect(() => {
    camera.position.copy(pos);
    camera.fov = fov;
    camera.updateProjectionMatrix();
    camera.lookAt(look);
  });
  return null;
};

const palette = PALETTES.dusk;

const Mesh: React.FC<{ params: TerrainParams; scene: SceneT; moves?: CameraMoveT[] }> = ({ params, scene, moves }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const geometry = useMemo(() => {
    const seg = 90;
    const g = new THREE.PlaneGeometry(EXTENT * 2, EXTENT * 2, seg, seg);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position as THREE.BufferAttribute;
    const colors = new Float32Array(pos.count * 3);
    const lo = new THREE.Color("#120a33");
    const mid = new THREE.Color("#4a2f9a");
    const hi = new THREE.Color("#ff7a59");
    const c = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const h = surfaceHeight(params.surface, pos.getX(i), pos.getZ(i));
      pos.setY(i, h);
      const k = Math.max(0, Math.min(1, h / 2.5));
      if (k < 0.5) c.copy(lo).lerp(mid, k * 2);
      else c.copy(mid).lerp(hi, (k - 0.5) * 2);
      colors.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    g.computeVertexNormals();
    return g;
  }, [params.surface]);

  const wire = useMemo(() => {
    const seg = 28;
    const g = new THREE.PlaneGeometry(EXTENT * 2, EXTENT * 2, seg, seg);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < pos.count; i++) pos.setY(i, surfaceHeight(params.surface, pos.getX(i), pos.getZ(i)));
    return g;
  }, [params.surface]);

  const path = useMemo(
    () => descentPath(params.surface, [params.startX, params.startZ], params.steps, params.lr),
    [params.surface, params.startX, params.startZ, params.steps, params.lr],
  );
  const startAt = resolveAnchor(params.descentAt, scene, 0.6);
  const progress = Math.max(0, Math.min(1, (t - startAt) / params.descentDur));
  const ball = sampleAlong(path, progress);

  const trail = useMemo(() => {
    if (!params.ball || progress <= 0.01) return null;
    const pts: THREE.Vector3[] = [];
    const n = 48;
    for (let i = 0; i <= n; i++) {
      const q = sampleAlong(path, (progress * i) / n);
      pts.push(new THREE.Vector3(q.x, q.y + 0.1, q.z));
    }
    return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 96, 0.035, 6, false);
  }, [path, progress, params.ball]);

  const cam = cameraAt(moves, scene, t, scene.duration);
  const radius = 15 / cam.scale;
  const ang = -0.55 + cam.orbit + Math.sin(t * 0.25) * 0.08;
  const camPos = new THREE.Vector3(Math.sin(ang) * radius, 7 + cam.crane - cam.y * 0.004, Math.cos(ang) * radius);
  const look = new THREE.Vector3(0, 0.2, 0);

  return (
    <>
      <CameraSync pos={camPos} look={look} fov={58 * cam.fov} />
      <color attach="background" args={[palette.sky[1]]} />
      <fog attach="fog" args={[palette.fog, 22, 52]} />
      <Environment palette={palette} />
      <Sky palette={palette} />
      <ambientLight intensity={0.3} />
      <directionalLight position={[4, 8, 3]} intensity={1.7} color={palette.key} />
      <pointLight position={[-6, 3, -4]} intensity={50} color={palette.rim} />
      <Dust t={t} palette={palette} />
      <mesh position={[0, -0.6, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[60, 64]} />
        <meshStandardMaterial color="#1b1040" roughness={0.55} metalness={0.4} />
      </mesh>
      <mesh geometry={geometry}>
        <meshPhysicalMaterial vertexColors roughness={0.45} metalness={0.15} clearcoat={0.5} clearcoatRoughness={0.4} />
      </mesh>
      <mesh geometry={wire} position={[0, 0.02, 0]}>
        <meshBasicMaterial color="#5eead4" wireframe transparent opacity={0.3} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
      </mesh>
      {trail ? (
        <mesh geometry={trail}>
          <meshBasicMaterial color="#ffb703" toneMapped={false} />
        </mesh>
      ) : null}
      {params.ball ? (
        <mesh position={[ball.x, ball.y + 0.28, ball.z]}>
          <sphereGeometry args={[0.3, 48, 32]} />
          <meshPhysicalMaterial color="#ffd166" emissive="#ff8a00" emissiveIntensity={2.4} roughness={0.15} metalness={0.8} clearcoat={1} toneMapped={false} />
        </mesh>
      ) : null}
      {params.ball ? <pointLight position={[ball.x, ball.y + 0.9, ball.z]} intensity={14} color="#ffb703" distance={7} /> : null}
      <Post palette={palette} focus={camPos.distanceTo(look)} rack={cam.blur} />
    </>
  );
};

/** Deterministic: every value derives from the Remotion frame, no useFrame. */
export const TerrainWorld: React.FC<{
  scene: SceneT;
  world: WorldT;
  camera?: CameraMoveT[];
  width?: number;
  height?: number;
}> = ({ scene, world, camera, width = 1080, height = 1920 }) => {
  const params = terrainParams(world.params);
  return (
    <ThreeCanvas width={width} height={height} camera={{ fov: 58, position: [0, 5, 9], near: 0.1, far: 120 }}>
      <Mesh params={params} scene={scene} moves={camera} />
    </ThreeCanvas>
  );
};
