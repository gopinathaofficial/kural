import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { NodeIcon } from "../primitives/Card";
import { accentOf, softOf } from "./helpers";
import type { SceneT } from "../timeline";

type Row = { icon: string; label: string };
type Side = { title: string; sub?: string; accent?: string; rows?: Row[]; note?: string };
type Props = { left?: Side; right?: Side; vs?: string };

const CARD_W = 460;
const CARD_H = 620;
const CARD_TOP = 360;

const SideCard: React.FC<{ side: Side }> = ({ side }) => {
  const accent = accentOf(side.accent);
  return (
    <div
      style={{
        width: CARD_W,
        height: CARD_H,
        borderRadius: R.xl,
        background: C.card,
        border: `2px solid ${accent}`,
        boxShadow: C.shadowLg,
        boxSizing: "border-box",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "34px 34px 28px",
      }}
    >
      <div style={{ fontFamily: F.display, fontWeight: 700, fontSize: 44, letterSpacing: -0.5, color: accent, textAlign: "center", lineHeight: 1.05 }}>{side.title}</div>
      {side.sub && <div style={{ marginTop: 6, fontFamily: F.mono, fontSize: 19, color: C.muted, letterSpacing: 0.3 }}>{side.sub}</div>}

      <div style={{ flex: 1, width: "100%", display: "flex", flexDirection: "column", justifyContent: "center", gap: 18, marginTop: 20 }}>
        {side.rows?.map((r, i) => (
          <div key={i} data-anim="row" style={{ display: "flex", alignItems: "center", gap: 16, opacity: 0 }}>
            <NodeIcon icon={<Icon name={r.icon} size={34} color={accent} />} size={64} radius={18} accent={accent} />
            <span style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.ink }}>{r.label}</span>
          </div>
        ))}
      </div>

      {side.note && (
        <div style={{ marginTop: 12, background: softOf(side.accent), border: `1.5px solid ${accent}`, color: accent, borderRadius: R.pill, padding: "10px 20px", fontFamily: F.mono, fontWeight: 700, fontSize: 19, letterSpacing: 0.3 }}>
          {side.note}
        </div>
      )}
    </div>
  );
};

export const ComparisonPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const left = p.left ?? { title: "" };
  const right = p.right ?? { title: "" };

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="leftCard"]'), { opacity: 0, x: -90 }, { opacity: 1, x: 0, duration: 0.6, ease: E.out }, 0.15);
    tl.fromTo(q('[data-anim="rightCard"]'), { opacity: 0, x: 90 }, { opacity: 1, x: 0, duration: 0.6, ease: E.out }, 0.3);
    tl.fromTo(q('[data-anim="vs"]'), { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.45, ease: E.backBig }, 0.5);
    tl.fromTo(q('[data-anim="row"]'), { opacity: 0, x: -24 }, { opacity: 1, x: 0, duration: 0.4, ease: E.out, stagger: 0.12 }, 0.65);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="leftCard" style={{ position: "absolute", left: 60, top: CARD_TOP, opacity: 0 }}>
        <SideCard side={left} />
      </div>
      <div data-anim="rightCard" style={{ position: "absolute", left: 600, top: CARD_TOP, opacity: 0 }}>
        <SideCard side={right} />
      </div>
      <div
        data-anim="vs"
        style={{
          position: "absolute",
          left: 540 - 48,
          top: CARD_TOP + CARD_H / 2 - 48,
          width: 96,
          height: 96,
          borderRadius: "50%",
          background: C.ink,
          color: C.onAccent,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          zIndex: 10,
          boxShadow: C.shadowLg,
          opacity: 0,
        }}
      >
        <span style={{ fontFamily: F.display, fontWeight: 700, fontSize: 34, letterSpacing: 1 }}>{p.vs ?? "VS"}</span>
      </div>
    </div>
  );
};
