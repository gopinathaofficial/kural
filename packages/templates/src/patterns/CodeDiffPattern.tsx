import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Side = { label?: string; lines?: string[] };
type Props = { before?: Side; after?: Side };

const Pane: React.FC<{ side: Side; tone: "before" | "after" }> = ({ side, tone }) => {
  const accent = tone === "before" ? C.red : C.green;
  const soft = tone === "before" ? C.redSoft : C.greenSoft;
  return (
    <div data-anim="pane" style={{ flex: 1, background: C.card, border: `2px solid ${accent}`, borderRadius: R.lg, overflow: "hidden", boxShadow: C.shadow, opacity: 0 }}>
      <div style={{ background: soft, color: accent, fontFamily: F.mono, fontWeight: 700, fontSize: 20, padding: "12px 16px", letterSpacing: 0.6 }}>
        {side.label ?? tone}
      </div>
      <div style={{ padding: "16px 16px 18px", fontFamily: F.mono, fontSize: 22, lineHeight: 1.5, color: C.ink }}>
        {(side.lines ?? []).map((ln, i) => (
          <div key={i} style={{ whiteSpace: "pre" }}>{ln || " "}</div>
        ))}
      </div>
    </div>
  );
};

export const CodeDiffPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="pane"]'), { opacity: 0, y: 28 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out, stagger: 0.16 }, 0.15);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", top: 380, left: 70, right: 70, display: "flex", gap: 22 }}>
        <Pane side={p.before ?? {}} tone="before" />
        <Pane side={p.after ?? {}} tone="after" />
      </div>
    </div>
  );
};
