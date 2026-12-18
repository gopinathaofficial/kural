import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { accentOf, softOf } from "./helpers";
import { wordLocal, type SceneT } from "../timeline";

type App = { icon: string; label: string; accent?: string };
type Props = { apps?: App[]; osLabel?: string };

const BOX_W = 300;
const BOX_H = 400;
const GAP = 30;

export const ProcessBoxPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const apps = p.apps ?? [];
  const memT = wordLocal(scene, "memory").start;
  const osT = wordLocal(scene, "system").start;
  const totalW = apps.length * BOX_W + (apps.length - 1) * GAP;
  const startX = Math.max(24, (1080 - totalW) / 2);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="box"]'), { opacity: 0, y: 46, scale: 0.9 }, { opacity: 1, y: 0, scale: 1, duration: 0.55, ease: E.back, stagger: 0.14 }, 0.2);
    tl.fromTo(q('[data-anim="osBar"]'), { opacity: 0, y: 34 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out }, Math.max(0.9, osT + 0.15));
    tl.fromTo(q('[data-anim="ram"]'), { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.4, ease: E.back, stagger: 0.1 }, Math.max(1.3, memT - 0.15));
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {apps.map((app, i) => {
        const accent = accentOf(app.accent);
        return (
          <div key={i} data-anim="box" style={{ position: "absolute", left: startX + i * (BOX_W + GAP), top: 400, width: BOX_W, height: BOX_H, borderRadius: R.xl, background: C.card, border: `2px solid ${accent}`, boxShadow: C.shadowLg, boxSizing: "border-box", display: "flex", flexDirection: "column", alignItems: "center", padding: "30px 22px 24px", opacity: 0 }}>
            <div style={{ width: 84, height: 84, borderRadius: 24, background: softOf(app.accent), display: "flex", alignItems: "center", justifyContent: "center" }}>
              <Icon name={app.icon} size={52} />
            </div>
            <div style={{ marginTop: 14, fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.ink }}>{app.label}</div>
            <div style={{ marginTop: 2, fontFamily: F.mono, fontSize: 16, color: C.muted, letterSpacing: 0.5 }}>process</div>
            <div style={{ flex: 1 }} />
            <div data-anim="ram" style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: 10, background: softOf(app.accent), border: `1.5px solid ${accent}`, borderRadius: R.md, padding: "12px 10px", boxSizing: "border-box", opacity: 0 }}>
              <Icon name="cpu" size={26} color={accent} />
              <span style={{ fontFamily: F.mono, fontWeight: 700, fontSize: 20, color: accent, letterSpacing: 0.3 }}>own memory</span>
            </div>
          </div>
        );
      })}

      <div data-anim="osBar" style={{ position: "absolute", left: startX, top: 856, width: totalW, height: 92, borderRadius: R.lg, background: C.ink, color: C.onAccent, display: "flex", alignItems: "center", justifyContent: "center", gap: 16, boxShadow: C.shadowLg, opacity: 0 }}>
        <Icon name="cpu" size={40} color={C.onAccent} />
        <span style={{ fontFamily: F.display, fontWeight: 700, fontSize: 30, letterSpacing: 1.2 }}>{p.osLabel ?? "Operating System"}</span>
      </div>
    </div>
  );
};
