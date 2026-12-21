import React, { useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import { Bloom, DepthOfField, EffectComposer, ToneMapping } from "@react-three/postprocessing";
import { ToneMappingMode } from "postprocessing";
import * as THREE from "three";
import { RGBELoader } from "three/examples/jsm/loaders/RGBELoader.js";
import { continueRender, delayRender, staticFile } from "remotion";
import { seeded } from "./random";

/** Art direction per world. Environment maps are CC0 HDRIs from Poly Haven (apps/renderer/public/env). */
export type Palette = {
  env: "venice_sunset" | "dikhololo_night" | "studio_small_09";
  envIntensity: number;
  sky: [string, string, string]; // top, horizon, below
  fog: string;
  key: string;
  rim: string;
  accent: string;
  dust: string;
  bloom: number;
};

export const PALETTES: Record<string, Palette> = {
  dusk: {
    env: "venice_sunset",
    envIntensity: 0.7,
    sky: ["#140a34", "#c0476b", "#2a1240"],
    fog: "#c0476b",
    key: "#ffd2a0",
    rim: "#6d4bff",
    accent: "#ffb703",
    dust: "#ffd9b0",
    bloom: 0.9,
  },
  night: {
    env: "dikhololo_night",
    envIntensity: 0.5,
    sky: ["#02030a", "#0b1d44", "#06122a"],
    fog: "#0b1d44",
    key: "#9ad7ff",
    rim: "#ff3d9a",
    accent: "#22d3ee",
    dust: "#7dd3fc",
    bloom: 1.1,
  },
  studio: {
    env: "studio_small_09",
    envIntensity: 0.9,
    sky: ["#0b1020", "#22356b", "#0a0f20"],
    fog: "#22356b",
    key: "#ffffff",
    rim: "#38bdf8",
    accent: "#a78bfa",
    dust: "#c4b5fd",
    bloom: 0.8,
  },
};

/** Loads a CC0 HDRI as the scene's image-based light. Missing file (e.g. web preview): skip silently. */
export const Environment: React.FC<{ palette: Palette }> = ({ palette }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const invalidate = useThree((s) => s.invalidate);
  useEffect(() => {
    const handle = delayRender(`env ${palette.env}`, { timeoutInMilliseconds: 30000 });
    let pm: THREE.PMREMGenerator | null = null;
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      invalidate();
      continueRender(handle);
    };
    new RGBELoader().load(
      staticFile(`env/${palette.env}_1k.hdr`),
      (tex) => {
        pm = new THREE.PMREMGenerator(gl);
        const env = pm.fromEquirectangular(tex).texture;
        scene.environment = env;
        scene.environmentIntensity = palette.envIntensity;
        tex.dispose();
        finish();
      },
      undefined,
      finish,
    );
    return () => {
      pm?.dispose();
      scene.environment = null;
      finish();
    };
  }, [gl, scene, invalidate, palette]);
  return null;
};

const SKY_VERT = `varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`;
const SKY_FRAG = `
varying vec3 vDir; uniform vec3 uTop; uniform vec3 uMid; uniform vec3 uLow;
void main(){
  float h = vDir.y;
  vec3 c = h > 0.0 ? mix(uMid, uTop, smoothstep(0.0, 0.7, h)) : mix(uMid, uLow, smoothstep(0.0, -0.4, h));
  gl_FragColor = vec4(c, 1.0);
}`;

/** Gradient sky dome that follows the camera, so there is always a horizon behind the world. */
export const Sky: React.FC<{ palette: Palette }> = ({ palette }) => {
  const camera = useThree((s) => s.camera);
  const uniforms = useMemo(
    () => ({
      uTop: { value: new THREE.Color(palette.sky[0]) },
      uMid: { value: new THREE.Color(palette.sky[1]) },
      uLow: { value: new THREE.Color(palette.sky[2]) },
    }),
    [palette],
  );
  return (
    <mesh position={camera.position} renderOrder={-10}>
      <sphereGeometry args={[70, 32, 16]} />
      <shaderMaterial vertexShader={SKY_VERT} fragmentShader={SKY_FRAG} uniforms={uniforms} side={THREE.BackSide} depthWrite={false} fog={false} />
    </mesh>
  );
};

/** Drifting dust motes. Pure function of time t. */
export const Dust: React.FC<{ t: number; palette: Palette; count?: number; spread?: number; seed?: number }> = ({
  t,
  palette,
  count = 260,
  spread = 16,
  seed = 3,
}) => {
  const base = useMemo(() => {
    const r = seeded(seed);
    const a = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      a[i * 3] = (r() - 0.5) * spread * 2;
      a[i * 3 + 1] = r() * spread * 0.7;
      a[i * 3 + 2] = (r() - 0.5) * spread * 2;
    }
    return a;
  }, [count, spread, seed]);
  const geo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    return g;
  }, [count]);
  const pos = geo.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < count; i++) {
    pos.setXYZ(
      i,
      base[i * 3] + Math.sin(t * 0.25 + i) * 0.35,
      ((base[i * 3 + 1] + t * 0.18 * (0.4 + (i % 5) * 0.15)) % (spread * 0.7)),
      base[i * 3 + 2] + Math.cos(t * 0.2 + i * 1.3) * 0.35,
    );
  }
  pos.needsUpdate = true;
  return (
    <points geometry={geo}>
      <pointsMaterial color={palette.dust} size={0.07} sizeAttenuation transparent opacity={0.65} depthWrite={false} blending={THREE.AdditiveBlending} toneMapped={false} fog={false} />
    </points>
  );
};

/** Bloom on bright emissives and a shallow depth of field that pulls toward `rack` (0..1). */
export const Post: React.FC<{ palette: Palette; focus: number; rack?: number }> = ({ palette, focus, rack = 0 }) => (
  <EffectComposer multisampling={0}>
    <>
      <DepthOfField worldFocusDistance={focus} worldFocusRange={Math.max(4, focus * 0.9) * (1 - rack * 0.7)} bokehScale={2.2 + rack * 4} height={540} />
      <Bloom intensity={palette.bloom} luminanceThreshold={0.85} luminanceSmoothing={0.25} mipmapBlur radius={0.7} />
      <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
    </>
  </EffectComposer>
);
