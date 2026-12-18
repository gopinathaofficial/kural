import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { accentOf, softOf } from "./helpers";
import { wordLocal, type SceneT } from "../timeline";

type Thread = { icon: string; label: string };
type Chip = { label: string; icon?: string };
type Props = { process?: { icon: string; label: string }; threads?: Thread[]; shared?: string; accent?: string; chips?: Chip[] };

const PANEL_W = 760;
const PANEL_TOP = 400;

export const ThreadsPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const accent = accentOf(p.accent ?? "green");
  const threads = p.threads ?? [];
  const memT = wordLocal(scene, "memory").start;
  const fastT = wordLocal(scene, "fast").start;
  const lightT = wordLocal(scene, "light").start;
  const left = (1080 - PANEL_W) / 2;

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="panel"]'), { opacity: 0, y: 44, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.6, ease: E.out }, 0.15);
    tl.fromTo(q('[data-anim="trow"]'), { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.4, ease: E.out, stagger: 0.14 }, 0.5);
    tl.fromTo(q('[data-anim="sharedMem"]'), { opacity: 0, scaleX: 0.8 }, { opacity: 1, scaleX: 1, duration: 0.45, ease: E.out }, Math.max(1.2, memT - 0.1));
    if (p.chips?.length) {
      tl.fromTo(q('[data-anim="chip"]'), { opacity: 0, y: -14, scale: 0.8 }, { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: E.back, stagger: 0.1 }, Math.max(1.4, Math.min(fastT || 9, lightT || 9) - 0.05));
    }
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {/* floating highlight chips */}
      {(p.chips ?? []).map((c, i) => (
        <div key={i} data-anim="chip" style={{ position: "absolute", top: PANEL_TOP - 16, [i === 0 ? "left" : "right"]: left + (i === 0 ? 20 : 20), display: "flex", alignItems: "center", gap: 7, background: C.ink, color: C.onAccent, borderRadius: R.pill, padding: "8px 16px", fontFamily: F.sans, fontWeight: 800, fontSize: 22, opacity: 0, zIndex: 6, boxShadow: C.shadow }}>
          {c.icon && <Icon name={c.icon} size={20} color={C.onAccent} />}
          {c.label}
        </div>
      ))}

      <div data-anim="panel" style={{ position: "absolute", left, top: PANEL_TOP, width: PANEL_W, minHeight: 620, borderRadius: R.xl, background: C.card, border: `2px solid ${accent}`, boxShadow: C.shadowLg, padding: "28px 30px 26px", boxSizing: "border-box", display: "flex", flexDirection: "column", opacity: 0 }}>
        {/* process header */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div style={{ width: 52, height: 52, borderRadius: 16, background: softOf(p.accent ?? "green"), display: "flex", alignItems: "center", justifyContent: "center" }}>
              <Icon name={p.process?.icon ?? "box"} size={34} />
            </div>
            <span style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.ink }}>{p.process?.label}</span>
          </div>
          <div style={{ fontFamily: F.mono, fontSize: 17, color: C.muted, border: `1.5px solid ${C.border}`, borderRadius: R.sm, padding: "6px 12px" }}>1 process</div>
        </div>

        {/* thread rows */}
        <div style={{ marginTop: 24, display: "flex", flexDirection: "column", gap: 16 }}>
          {threads.map((t, i) => (
            <div key={i} data-anim="trow" style={{ display: "flex", alignItems: "center", gap: 14, opacity: 0 }}>
              <div style={{ width: 96, display: "flex", alignItems: "center", gap: 8, color: accent, flexShrink: 0 }}>
                <Icon name={t.icon} size={26} color={accent} />
                <span style={{ fontFamily: F.mono, fontSize: 18, color: C.muted }}>{t.label}</span>
              </div>
              <div style={{ flex: 1, height: 44, borderRadius: R.pill, border: `2px solid ${accentOf(p.accent ?? "green")}88`, background: softOf(p.accent ?? "green"), position: "relative" }}>
                <div style={{ position: "absolute", left: 12, right: 12, top: "50%", borderTop: `2px dashed ${accent}55` }} />
                <div style={{ position: "absolute", top: "50%", marginTop: -9, left: 14, width: 18, height: 18, borderRadius: "50%", background: accent }} />
              </div>
            </div>
          ))}
        </div>

        {/* shared memory */}
        <div style={{ flex: 1 }} />
        <div data-anim="sharedMem" style={{ marginTop: 26, height: 66, flexShrink: 0, borderRadius: R.md, border: `2px solid ${accent}`, background: softOf(p.accent ?? "green"), display: "flex", alignItems: "center", gap: 12, padding: "0 18px", boxSizing: "border-box", opacity: 0 }}>
          <Icon name="cpu" size={28} color={accent} />
          <span style={{ fontFamily: F.mono, fontWeight: 500, fontSize: 22, color: accent, letterSpacing: 0.2 }}>{p.shared ?? "shared memory"}</span>
        </div>
      </div>
    </div>
  );
};
