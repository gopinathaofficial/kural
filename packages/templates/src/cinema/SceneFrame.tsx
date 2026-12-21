import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { SceneT } from "../timeline";
import { WORLDS } from "../worlds";
import { Backdrop, assetSrc } from "./Backdrop";
import { resolveAnchor } from "./camera";
import { EraTicker } from "./EraTicker";
import { Grade } from "./Grade";
import { HeroOverlay, heroFor } from "./HeroOverlay";
import { Motif } from "./Motif";
import type { BackdropT, CameraMoveT, GradeT, VisualT, WorldT } from "./types";

export const hasVisual = (scene: SceneT): scene is SceneT & { visual: VisualT } => {
  const v = (scene as { visual?: unknown }).visual;
  return !!v && typeof v === "object" && Object.keys(v as object).length > 0;
};

export type Segment = {
  start: number;
  end: number;
  backdrop?: BackdropT;
  world?: WorldT;
  worldClip?: string;
  camera?: CameraMoveT[];
  grade?: GradeT;
  cut: "flash" | "whip" | "none";
};

/** Scene visual -> ordered shots. The base visual is shot 0, `visual.shots` are cuts inside the scene. */
export function segmentsOf(scene: SceneT, v: VisualT): Segment[] {
  const total = scene.duration;
  const extra = (v.shots ?? [])
    .map((s) => ({ s, at: Math.min(total - 0.4, Math.max(0.4, resolveAnchor(s.at, scene, 0))) }))
    .sort((a, b) => a.at - b.at);
  const segs: Segment[] = [
    { start: 0, end: extra[0]?.at ?? total, backdrop: v.backdrop, world: v.world, worldClip: v.worldClip, camera: v.camera, grade: v.grade, cut: "none" },
  ];
  extra.forEach(({ s, at }, i) => {
    segs.push({
      start: at,
      end: extra[i + 1]?.at ?? total,
      backdrop: s.backdrop,
      world: s.world,
      worldClip: s.worldClip,
      camera: s.camera,
      grade: s.grade,
      cut: s.cut ?? "flash",
    });
  });
  return segs;
}

/** The same scene seen from a shot's start: word anchors and camera times become shot-relative. */
export const shotScene = (scene: SceneT, seg: Segment): SceneT => ({
  ...scene,
  start: scene.start + seg.start,
  duration: Math.max(0.1, seg.end - seg.start),
});

const CutFlash: React.FC<{ kind: "flash" | "whip" }> = ({ kind }) => {
  const frame = useCurrentFrame();
  const a = interpolate(frame, [0, 6], [1, 0], { extrapolateRight: "clamp" });
  if (kind === "whip") {
    return <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.55) 50%, rgba(255,255,255,0) 100%)", opacity: a, transform: `translateX(${(1 - a) * 60}%)` }} />;
  }
  return <AbsoluteFill style={{ background: "#fff", opacity: a * 0.5 }} />;
};

const Layers: React.FC<{ scene: SceneT; seg: Segment; accentGrade?: GradeT }> = ({ scene, seg }) => {
  const World = seg.world ? WORLDS[seg.world.kit] : undefined;
  const local = shotScene(scene, seg);
  const frame = useCurrentFrame();
  // A small punch-in on every cut makes the edit feel intentional.
  const punch = seg.cut === "none" ? 1 : 1 + 0.06 * Math.max(0, 1 - frame / 8);
  return (
    <AbsoluteFill style={{ transform: `scale(${punch})` }}>
      <Backdrop backdrop={seg.backdrop} scene={local} moves={seg.camera} />
      {seg.worldClip ? (
        <AbsoluteFill>
          <OffthreadVideo src={assetSrc(seg.worldClip)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      ) : World && seg.world ? (
        <AbsoluteFill>
          <World scene={local} world={seg.world} camera={seg.camera} />
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};

/**
 * Layer stack for a scene that carries `visual`: one or more shots (backdrop and/or 3D world),
 * caption scrim, hero headline or template card, cues and grade.
 */
export const SceneFrame: React.FC<{ scene: SceneT; children: React.ReactNode }> = ({ scene, children }) => {
  const v = (scene as unknown as { visual: VisualT }).visual;
  const { fps } = useVideoConfig();
  const cues = Array.isArray(v.cues) ? v.cues : [];
  const era = cues.find((c) => c.do === "eraTicker" && c.value);
  const overlay = v.overlay ?? "hero";
  const hero = overlay === "hero" ? heroFor(scene, v.hero) : null;
  const segs = segmentsOf(scene, v);
  return (
    <AbsoluteFill data-qa="sceneFrame">
      {segs.map((seg, i) => {
        const from = Math.round(seg.start * fps);
        const dur = Math.max(1, Math.round((seg.end - seg.start) * fps) + (i === segs.length - 1 ? 2 : 0));
        return (
          <Sequence key={i} from={from} durationInFrames={dur} layout="none">
            <AbsoluteFill>
              <Layers scene={scene} seg={seg} />
              {seg.cut !== "none" ? <CutFlash kind={seg.cut} /> : null}
            </AbsoluteFill>
          </Sequence>
        );
      })}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.35) 0%, transparent 22%, transparent 40%, rgba(0,0,0,0.5) 56%, rgba(0,0,0,0.62) 72%, rgba(0,0,0,0.7) 100%)",
        }}
      />
      {overlay === "pattern" || (overlay === "hero" && !hero && scene.type !== "metaphor") ? children : null}
      {hero ? <HeroOverlay scene={scene} hero={hero} shiftDown={!!era} /> : null}
      {(v.motifs ?? []).map((m, i) => (
        <Motif key={i} scene={scene} motif={m} />
      ))}
      {era ? <EraTicker value={String(era.value)} from={resolveAnchor(era.at, scene, 0.2)} /> : null}
      <Grade grade={v.grade ?? segs[0].grade} />
    </AbsoluteFill>
  );
};

/** Renders only the 3D world of a scene or shot. The renderer bakes this once per shot and caches the clip. */
export const WorldShot: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const v = (scene as unknown as { visual?: VisualT }).visual;
  const World = v?.world ? WORLDS[v.world.kit] : undefined;
  return (
    <AbsoluteFill style={{ background: "#05070f" }}>
      {World && v?.world ? <World scene={scene} world={v.world} camera={v.camera} /> : null}
    </AbsoluteFill>
  );
};
