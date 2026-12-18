import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { wordLocal, type SceneT } from "../timeline";

type Props = { data?: string; left?: string; right?: string };

export const RacePattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);

  const moveT = Math.max(0.15, wordLocal(scene, "two").start + 0.1);
  const collisionT = wordLocal(scene, "time").start;
  const raceT = wordLocal(scene, "race").start;
  const bugT = wordLocal(scene, "bug").start;
  const stampAt = Math.max(collisionT + 0.15, Math.min(raceT || bugT, bugT) - 0.05);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="cell"]'), { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.5, ease: E.back }, 0.2);
    tl.fromTo(q('[data-anim="chipL"], [data-anim="chipR"]'), { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out, stagger: 0.1 }, 0.3);
    tl.to(q('[data-anim="chipL"]'), { x: 200, duration: 0.55, ease: E.outSoft }, moveT);
    tl.to(q('[data-anim="chipR"]'), { x: -200, duration: 0.55, ease: E.outSoft }, moveT);
    tl.to(q('[data-anim="cell"]'), { x: -8, duration: 0.05, repeat: 7, yoyo: true, ease: "none" }, collisionT);
    tl.fromTo(
      q('[data-anim="bugStamp"]'),
      { opacity: 0, scale: 2.2, rotation: 12 },
      { opacity: 1, scale: 1, rotation: -6, duration: 0.42, ease: E.backBig },
      stampAt,
    );
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {/* shared data cell */}
      <div data-anim="cell" style={{ position: "absolute", left: 390, top: 620, width: 300, height: 150, borderRadius: R.lg, background: C.card, border: `2px solid ${C.primary}`, boxShadow: C.shadowLg, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 6, opacity: 0 }}>
        <div style={{ fontFamily: F.mono, fontSize: 15, color: C.muted, letterSpacing: 1 }}>SHARED DATA</div>
        <div style={{ fontFamily: F.mono, fontWeight: 700, fontSize: 34, color: C.ink }}>{p.data ?? "count = 5"}</div>
      </div>

      {/* thread chips */}
      <div data-anim="chipL" style={{ position: "absolute", left: 150, top: 470, display: "flex", alignItems: "center", gap: 10, background: C.ink, color: C.onAccent, borderRadius: R.pill, padding: "14px 24px", fontFamily: F.sans, fontWeight: 700, fontSize: 26, opacity: 0, boxShadow: C.shadow }}>
        <Icon name="cpu" size={24} color={C.onAccent} /> {p.left ?? "Thread A"}
      </div>
      <div data-anim="chipR" style={{ position: "absolute", left: 770, top: 470, display: "flex", alignItems: "center", gap: 10, background: C.ink, color: C.onAccent, borderRadius: R.pill, padding: "14px 24px", fontFamily: F.sans, fontWeight: 700, fontSize: 26, opacity: 0, boxShadow: C.shadow }}>
        {p.right ?? "Thread B"} <Icon name="cpu" size={24} color={C.onAccent} />
      </div>

      {/* convergence arrows */}
      <div style={{ position: "absolute", left: 300, top: 520, width: 0, height: 90, borderLeft: `3px dashed ${C.faint}` }} />
      <div style={{ position: "absolute", left: 780, top: 520, width: 0, height: 90, borderLeft: `3px dashed ${C.faint}` }} />

      {/* BUG stamp */}
      <div data-anim="bugStamp" style={{ position: "absolute", left: 390, top: 640, width: 300, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, opacity: 0, pointerEvents: "none" }}>
        <Icon name="bug" size={110} />
        <div style={{ fontFamily: F.display, fontWeight: 700, fontSize: 72, letterSpacing: 6, color: C.red, textShadow: "0 6px 20px rgba(239,68,68,0.3)" }}>BUG</div>
      </div>
    </div>
  );
};
