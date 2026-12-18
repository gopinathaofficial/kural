import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { Eyebrow } from "../primitives/Card";
import { accentOf } from "./helpers";
import type { SceneT } from "../timeline";

type Props = { eyebrow?: string; term?: string; definition?: string; accent?: string };

export const KeyPointPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const accent = accentOf(p.accent);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="eyebrow"]'), { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="card"]'), { opacity: 0, y: 46, scale: 0.94 }, { opacity: 1, y: 0, scale: 1, duration: 0.6, ease: E.back }, 0.25);
    tl.fromTo(q('[data-anim="term"]'), { opacity: 0, scale: 0.8 }, { opacity: 1, scale: 1, duration: 0.6, ease: E.backBig }, 0.55);
    tl.fromTo(q('[data-anim="def"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out }, 0.85);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", top: 360, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <div data-anim="eyebrow" style={{ opacity: 0 }}><Eyebrow accent={accent}>{p.eyebrow ?? "KEY TAKEAWAY"}</Eyebrow></div>
      </div>
      <div data-anim="card" style={{ position: "absolute", left: 140, right: 140, top: 470, borderRadius: R.xl, background: C.card, border: `2px solid ${accent}`, boxShadow: C.shadowLg, padding: "70px 40px", display: "flex", flexDirection: "column", alignItems: "center", opacity: 0 }}>
        <div data-anim="term" style={{ fontFamily: F.display, fontWeight: 700, fontSize: 84, letterSpacing: -1.5, color: C.ink, textAlign: "center", lineHeight: 1.05, opacity: 0 }}>{p.term}</div>
        <div style={{ width: 120, height: 4, borderRadius: 2, background: accent, margin: "30px 0 26px" }} />
        <div data-anim="def" style={{ fontFamily: F.sans, fontWeight: 600, fontSize: 36, color: C.muted, textAlign: "center", lineHeight: 1.3, opacity: 0 }}>{p.definition}</div>
      </div>
    </div>
  );
};
