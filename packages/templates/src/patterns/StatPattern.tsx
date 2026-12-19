import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { value?: string; label?: string; caption?: string; delta?: string };

export const StatPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="card"]'), { opacity: 0, y: 36, scale: 0.94 }, { opacity: 1, y: 0, scale: 1, duration: 0.55, ease: E.back }, 0.15);
    tl.fromTo(q('[data-anim="value"]'), { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.55, ease: E.backBig }, 0.4);
    tl.fromTo(q('[data-anim="meta"]'), { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.7);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="card" style={{ position: "absolute", left: 120, right: 120, top: 430, borderRadius: R.xl, background: C.card, border: `2px solid ${C.primary}`, boxShadow: C.shadowLg, padding: "56px 40px", display: "flex", flexDirection: "column", alignItems: "center", opacity: 0 }}>
        {p.delta && (
          <div data-anim="meta" style={{ fontFamily: F.mono, fontWeight: 700, fontSize: 24, color: C.green, background: C.greenSoft, borderRadius: R.pill, padding: "8px 16px", opacity: 0 }}>
            {p.delta}
          </div>
        )}
        <div data-anim="value" style={{ marginTop: 18, fontFamily: F.display, fontWeight: 700, fontSize: 128, letterSpacing: -3, color: C.primary, lineHeight: 1, opacity: 0 }}>
          {p.value ?? "0"}
        </div>
        <div data-anim="meta" style={{ marginTop: 18, fontFamily: F.sans, fontWeight: 800, fontSize: 36, color: C.ink, textAlign: "center", opacity: 0 }}>
          {p.label}
        </div>
        {p.caption && (
          <div data-anim="meta" style={{ marginTop: 10, fontFamily: F.sans, fontWeight: 500, fontSize: 26, color: C.muted, textAlign: "center", opacity: 0 }}>
            {p.caption}
          </div>
        )}
      </div>
    </div>
  );
};
