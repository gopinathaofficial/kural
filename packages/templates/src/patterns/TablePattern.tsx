import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { title?: string; columns?: string[]; rows?: string[][] };

export const TablePattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const columns = (p.columns ?? []).slice(0, 4);
  const rows = p.rows ?? [];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="title"]'), { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="table"]'), { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out }, 0.25);
    tl.fromTo(q('[data-anim="row"]'), { opacity: 0, x: -16 }, { opacity: 1, x: 0, duration: 0.3, ease: E.out, stagger: 0.1 }, 0.5);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {p.title && (
        <div data-anim="title" style={{ position: "absolute", top: 310, left: 0, right: 0, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 52, color: C.ink, opacity: 0 }}>
          {p.title}
        </div>
      )}
      <div data-anim="table" style={{ position: "absolute", top: p.title ? 400 : 340, left: 80, right: 80, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.xl, boxShadow: C.shadowLg, overflow: "hidden", opacity: 0 }}>
        <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.max(columns.length, 1)}, 1fr)`, background: C.primarySoft, padding: "18px 22px" }}>
          {columns.map((col) => (
            <div key={col} style={{ fontFamily: F.mono, fontWeight: 700, fontSize: 22, color: C.primary, letterSpacing: 0.4 }}>{col}</div>
          ))}
        </div>
        {rows.map((row, i) => (
          <div key={i} data-anim="row" style={{ display: "grid", gridTemplateColumns: `repeat(${Math.max(columns.length, 1)}, 1fr)`, padding: "18px 22px", borderTop: `1px solid ${C.border}`, opacity: 0 }}>
            {columns.map((_, j) => (
              <div key={j} style={{ fontFamily: F.sans, fontWeight: j === 0 ? 800 : 600, fontSize: 26, color: j === 0 ? C.ink : C.muted }}>{row[j] ?? ""}</div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
};
