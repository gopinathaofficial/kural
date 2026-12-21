import React, { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { WorldProps } from "./index";
import { Stage, num, seeded, smooth } from "./stage";

/* ───────────────────────── network (backprop) ───────────────────────── */

export type NetworkParams = { layers: number[]; direction: "forward" | "backward"; pulseAt: number | string; pulseDur: number };

export function networkParams(p: Record<string, unknown> | undefined): NetworkParams {
  const raw = p ?? {};
  const layers = Array.isArray(raw.layers)
    ? (raw.layers as unknown[]).slice(0, 8).map((n) => Math.round(num(n, 3, 1, 12)))
    : [3, 5, 5, 2];
  return {
    layers: layers.length >= 2 ? layers : [3, 5, 5, 2],
    direction: raw.direction === "backward" ? "backward" : "forward",
    pulseAt: typeof raw.pulseAt === "string" ? raw.pulseAt : num(raw.pulseAt, 0.8, 0, 600),
    pulseDur: num(raw.pulseDur, 2.4, 0.2, 60),
  };
}

export function networkLayout(layers: number[]): { nodes: Array<[number, number, number, number]>; edges: Array<[number, number]> } {
  const nodes: Array<[number, number, number, number]> = []; // x,y,z,layer
  const byLayer: number[][] = [];
  layers.forEach((count, li) => {
    const ids: number[] = [];
    for (let i = 0; i < count; i++) {
      const x = (li - (layers.length - 1) / 2) * 3;
      const y = (i - (count - 1) / 2) * 1.5;
      ids.push(nodes.length);
      nodes.push([x, y, 0, li]);
    }
    byLayer.push(ids);
  });
  const edges: Array<[number, number]> = [];
  for (let li = 0; li < byLayer.length - 1; li++) for (const a of byLayer[li]) for (const b of byLayer[li + 1]) edges.push([a, b]);
  return { nodes, edges };
}

export const NetworkWorld: React.FC<WorldProps> = ({ scene, world, camera }) => {
  const p = networkParams(world.params);
  const { nodes, edges } = useMemo(() => networkLayout(p.layers), [p.layers.join(",")]);
  const lineGeo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const arr: number[] = [];
    for (const [a, b] of edges) arr.push(nodes[a][0], nodes[a][1], 0, nodes[b][0], nodes[b][1], 0);
    g.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
    return g;
  }, [nodes, edges]);
  const last = p.layers.length - 1;
  return (
    <Stage scene={scene} moves={camera} radius={21} height={1.5} target={[0, -1, 0]} fov={62} palette="night">
      {({ t, at }) => {
        const start = at(p.pulseAt, 0.8);
        const prog = (t - start) / p.pulseDur; // 0..1 across layers
        const head = p.direction === "forward" ? prog * last : (1 - prog) * last;
        return (
          <>
            <lineSegments geometry={lineGeo}>
              <lineBasicMaterial color="#22d3ee" transparent opacity={0.5} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
            </lineSegments>
            {nodes.map(([x, y, z, layer], i) => {
              const hit = prog < 0 || prog > 1.15 ? 0 : Math.max(0, 1 - Math.abs(layer - head) * 1.2);
              const color = p.direction === "backward" ? "#ff4d8d" : "#ffc233";
              return (
                <mesh key={i} position={[x, y, z]} scale={1 + hit * 0.45}>
                  <sphereGeometry args={[0.42, 32, 24]} />
                  <meshPhysicalMaterial color={hit > 0.05 ? color : "#0b1c3d"} emissive={hit > 0.05 ? color : "#22d3ee"} emissiveIntensity={hit > 0.05 ? 1.5 + hit * 3 : 0.55} roughness={0.18} metalness={0.5} clearcoat={1} toneMapped={false} />
                </mesh>
              );
            })}
            {prog >= 0 && prog <= 1
              ? edges.map(([a, b], i) => {
                  const fa = p.direction === "forward" ? nodes[a][3] : nodes[b][3];
                  const k = Math.max(0, Math.min(1, p.direction === "forward" ? head - fa : fa - head));
                  if (k <= 0 || k >= 1) return null;
                  const from = p.direction === "forward" ? nodes[a] : nodes[b];
                  const to = p.direction === "forward" ? nodes[b] : nodes[a];
                  return (
                    <mesh key={`p${i}`} position={[from[0] + (to[0] - from[0]) * k, from[1] + (to[1] - from[1]) * k, 0.05]}>
                      <sphereGeometry args={[0.13, 12, 10]} />
                      <meshBasicMaterial color={p.direction === "backward" ? "#ff7aa8" : "#ffe08a"} toneMapped={false} />
                    </mesh>
                  );
                })
              : null}
          </>
        );
      }}
    </Stage>
  );
};

/* ───────────────────────── field (scale shots) ───────────────────────── */

export type FieldParams = { count: number; revealAt: number | string; revealDur: number; pullBack: number };
export function fieldParams(p: Record<string, unknown> | undefined): FieldParams {
  const raw = p ?? {};
  return {
    count: Math.round(num(raw.count, 1600, 16, 4000)),
    revealAt: typeof raw.revealAt === "string" ? raw.revealAt : num(raw.revealAt, 0.4, 0, 600),
    revealDur: num(raw.revealDur, 3, 0.2, 60),
    pullBack: num(raw.pullBack, 18, 0, 60),
  };
}

export function fieldPositions(count: number, seed = 7): Float32Array {
  const rand = seeded(seed);
  const cols = Math.ceil(Math.sqrt(count));
  const out = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const c = i % cols;
    const r = Math.floor(i / cols);
    out[i * 3] = (c - cols / 2) * 0.55 + (rand() - 0.5) * 0.15;
    out[i * 3 + 1] = (rand() - 0.5) * 1.4;
    out[i * 3 + 2] = (r - cols / 2) * 0.55 + (rand() - 0.5) * 0.15;
  }
  return out;
}

const FieldMesh: React.FC<{ positions: Float32Array; reveal: number; t: number }> = ({ positions, reveal, t }) => {
  const ref = useRef<THREE.InstancedMesh>(null);
  const count = positions.length / 3;
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const m = new THREE.Matrix4();
    const c = new THREE.Color();
    for (let i = 0; i < count; i++) {
      const order = i / count;
      const k = smooth((reveal * 1.25 - order) * 4);
      const pulse = 1 + 0.25 * Math.sin(t * 2 + i * 0.37);
      const s = 0.38 * k * pulse;
      m.compose(
        new THREE.Vector3(positions[i * 3], positions[i * 3 + 1] + Math.sin(t + i) * 0.05, positions[i * 3 + 2]),
        new THREE.Quaternion(),
        new THREE.Vector3(s, s, s),
      );
      mesh.setMatrixAt(i, m);
      if (i % 17 === 0) c.setHSL(i % 34 === 0 ? 0.93 : 0.11, 1, 0.58);
      else c.setHSL(0.5 + ((i * 7) % 29) * 0.006 + 0.08 * Math.sin(order * 6), 0.85, 0.42 + 0.12 * k);
      mesh.setColorAt(i, c);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  });
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]}>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial roughness={0.25} metalness={0.55} emissive="#1030a0" emissiveIntensity={0.35} />
    </instancedMesh>
  );
};

export const FieldWorld: React.FC<WorldProps> = ({ scene, world, camera }) => {
  const p = fieldParams(world.params);
  const positions = useMemo(() => fieldPositions(p.count), [p.count]);
  return (
    <Stage
      scene={scene}
      moves={camera}
      radius={10}
      height={6}
      fov={60}
      rig={({ t, at, cam }) => {
        const start = at(p.revealAt, 0.4);
        const k = smooth((t - start) / p.revealDur);
        const r = (6 + p.pullBack * k) / cam.scale;
        return { pos: [Math.sin(cam.orbit) * r, 4 + 9 * k + cam.crane, Math.cos(cam.orbit) * r], look: [0, 0, 0] };
      }}
    >
      {({ t, at }) => (
        <>
          <FieldMesh positions={positions} reveal={smooth((t - at(p.revealAt, 0.4)) / p.revealDur)} t={t} />
          <mesh position={[0, -1.3, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[120, 120]} />
            <meshStandardMaterial color="#04060f" roughness={0.2} metalness={0.9} />
          </mesh>
          <gridHelper args={[120, 120, "#1d4ed8", "#0e2a6b"]} position={[0, -1.28, 0]} />
        </>
      )}
    </Stage>
  );
};

/* ───────────────────────── corridor (timelines) ───────────────────────── */

export type CorridorParams = { pillars: number; speed: number; highlightAt: number | string };
export function corridorParams(p: Record<string, unknown> | undefined): CorridorParams {
  const raw = p ?? {};
  return {
    pillars: Math.round(num(raw.pillars, 24, 4, 80)),
    speed: num(raw.speed, 1.6, 0, 10),
    highlightAt: typeof raw.highlightAt === "string" ? raw.highlightAt : num(raw.highlightAt, 1.5, 0, 600),
  };
}

export const CorridorWorld: React.FC<WorldProps> = ({ scene, world, camera }) => {
  const p = corridorParams(world.params);
  const heights = useMemo(() => {
    const rand = seeded(11);
    return Array.from({ length: p.pillars }, () => 1.4 + rand() * 3);
  }, [p.pillars]);
  return (
    <Stage
      scene={scene}
      moves={camera}
      palette="night"
      fov={64}
      rig={({ t, cam }) => ({ pos: [Math.sin(cam.orbit) * 1.2 + cam.x * 0.004, 1.6 + cam.crane, 4 - t * p.speed], look: [0, 1.6, -8 - t * p.speed] })}
    >
      {({ t, at }) => {
        const hl = at(p.highlightAt, 1.5);
        const lit = Math.floor(Math.max(0, t - hl) * 4);
        return (
          <>
            <mesh position={[0, -0.01, -p.pillars * 1.1]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[7, p.pillars * 2.6]} />
              <meshStandardMaterial color="#070b16" roughness={0.12} metalness={0.95} />
            </mesh>
            {heights.map((h, i) => {
              const z = -i * 2.2;
              const on = t >= hl && i === lit;
              return [-2.2, 2.2].map((x) => (
                <mesh key={`${i}${x}`} position={[x, h / 2, z]}>
                  <boxGeometry args={[0.7, h, 0.7]} />
                  <meshStandardMaterial color="#0f172a" emissive={on ? "#ffb703" : "#06b6d4"} emissiveIntensity={on ? 3.2 : 0.35} roughness={0.25} metalness={0.7} toneMapped={false} />
                </mesh>
              ));
            })}
          </>
        );
      }}
    </Stage>
  );
};

/* ───────────────────────── stack (systems) ───────────────────────── */

export type StackParams = { blocks: number; riseAt: number | string; riseDur: number };
export function stackParams(p: Record<string, unknown> | undefined): StackParams {
  const raw = p ?? {};
  return {
    blocks: Math.round(num(raw.blocks, 5, 1, 12)),
    riseAt: typeof raw.riseAt === "string" ? raw.riseAt : num(raw.riseAt, 0.5, 0, 600),
    riseDur: num(raw.riseDur, 2.5, 0.2, 60),
  };
}

export const StackWorld: React.FC<WorldProps> = ({ scene, world, camera }) => {
  const p = stackParams(world.params);
  return (
    <Stage scene={scene} moves={camera} radius={11} height={4} target={[0, p.blocks * 0.4, 0]} fov={55} palette="studio">
      {({ t, at }) => {
        const start = at(p.riseAt, 0.5);
        return (
          <>
            {Array.from({ length: p.blocks }, (_, i) => {
              const k = smooth((t - start - i * (p.riseDur / p.blocks)) / 0.6);
              const y = i * 0.9 + (1 - k) * 6;
              return (
                <mesh key={i} position={[Math.sin(i * 0.5) * 0.15, y, 0]} scale={[1, k > 0 ? 1 : 0.0001, 1]}>
                  <boxGeometry args={[3.2, 0.7, 2.2]} />
                  <meshPhysicalMaterial color={i % 2 ? "#1e40af" : "#4c1d95"} emissive={i % 2 ? "#38bdf8" : "#a78bfa"} emissiveIntensity={0.35 + 2 * (1 - k)} roughness={0.2} metalness={0.85} clearcoat={1} toneMapped={false} />
                </mesh>
              );
            })}
            <mesh position={[0, -0.5, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <circleGeometry args={[9, 64]} />
              <meshStandardMaterial color="#060a16" roughness={0.15} metalness={0.9} />
            </mesh>
            <mesh position={[0, -0.47, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[4.2, 4.3, 96]} />
              <meshBasicMaterial color="#38bdf8" toneMapped={false} />
            </mesh>
          </>
        );
      }}
    </Stage>
  );
};

/* ───────────────────────── orbit (systems, models, "the core idea") ───────────────────────── */

export type OrbitParams = { rings: number; satellites: number; pulseAt: number | string };
export function orbitParams(p: Record<string, unknown> | undefined): OrbitParams {
  const raw = p ?? {};
  return {
    rings: Math.round(num(raw.rings, 3, 1, 6)),
    satellites: Math.round(num(raw.satellites, 5, 1, 9)),
    pulseAt: typeof raw.pulseAt === "string" ? raw.pulseAt : num(raw.pulseAt, 1, 0, 600),
  };
}

const ORBIT_COLORS = ["#ff5c8a", "#ffd166", "#4cc9f0", "#9b7bff", "#6ee7b7", "#ff9a4d"];

/** A glowing core with tilted rings and satellites: reads as "a system / a model / the core idea". */
export const OrbitWorld: React.FC<WorldProps> = ({ scene, world, camera }) => {
  const p = orbitParams(world.params);
  return (
    <Stage scene={scene} moves={camera} radius={11} height={2.2} target={[0, 0, 0]} fov={55} palette="night">
      {({ t, at }) => {
        const pulse = Math.max(0, 1 - Math.abs(t - at(p.pulseAt, 1)) * 1.6);
        const core = 1 + 0.12 * Math.sin(t * 2.2) + 0.5 * pulse;
        return (
          <>
            <mesh scale={core}>
              <icosahedronGeometry args={[1.25, 3]} />
              <meshPhysicalMaterial color="#10142a" roughness={0.15} metalness={0.8} emissive="#5b6cff" emissiveIntensity={1.6 + pulse * 2} clearcoat={1} toneMapped={false} />
            </mesh>
            <pointLight color="#7a8cff" intensity={40 + pulse * 120} distance={30} />
            {Array.from({ length: p.rings }, (_, i) => {
              const r = 2.6 + i * 1.35;
              const tilt = 0.5 + i * 0.55;
              return (
                <group key={i} rotation={[tilt, i * 0.8, t * (0.12 + i * 0.05) * (i % 2 ? -1 : 1)]}>
                  <mesh>
                    <torusGeometry args={[r, 0.022, 12, 160]} />
                    <meshBasicMaterial color={ORBIT_COLORS[i % ORBIT_COLORS.length]} toneMapped={false} transparent opacity={0.85} />
                  </mesh>
                </group>
              );
            })}
            {Array.from({ length: p.satellites }, (_, i) => {
              const ring = i % p.rings;
              const r = 2.6 + ring * 1.35;
              const a = t * (0.5 + ring * 0.18) * (ring % 2 ? -1 : 1) + (i * Math.PI * 2) / p.satellites;
              const tilt = 0.5 + ring * 0.55;
              const v = new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, 0).applyEuler(new THREE.Euler(tilt, ring * 0.8, t * (0.12 + ring * 0.05) * (ring % 2 ? -1 : 1)));
              const c = ORBIT_COLORS[(i + 1) % ORBIT_COLORS.length];
              return (
                <mesh key={i} position={v} scale={0.28 + (i % 3) * 0.08}>
                  <sphereGeometry args={[1, 32, 32]} />
                  <meshStandardMaterial color={c} emissive={c} emissiveIntensity={2.2} toneMapped={false} roughness={0.2} />
                </mesh>
              );
            })}
          </>
        );
      }}
    </Stage>
  );
};
