import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { title?: string; highlight?: string; curves?: string[] };

const CURVES: Record<string, { color: string; d: string }> = {
  "O(1)": { color: "#10B981", d: "M 40 250 L 520 250" },
  "O(log n)": { color: "#2E5BFF", d: "M 40 250 C 140 248, 220 210, 520 150" },
  "O(n)": { color: "#F59E0B", d: "M 40 250 L 520 70" },
  "O(n²)": { color: "#EF4444", d: "M 40 250 C 180 248, 300 180, 520 20" },
  "O(n^2)": { color: "#EF4444", d: "M 40 250 C 180 248, 300 180, 520 20" },
};

export const ComplexityPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const curves = p.curves?.length ? p.curves : ["O(1)", "O(log n)", "O(n)", "O(n²)"];
  const highlight = p.highlight ?? curves[0];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="card"]'), { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out }, 0.12);
    tl.fromTo(q('[data-anim="curve"]'), { opacity: 0 }, { opacity: 1, duration: 0.45, ease: E.out, stagger: 0.12 }, 0.4);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="card" style={{ position: "absolute", left: 90, right: 90, top: 340, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.xl, boxShadow: C.shadowLg, padding: "28px 28px 22px", opacity: 0 }}>
        {p.title && <div style={{ fontFamily: F.display, fontWeight: 700, fontSize: 40, color: C.ink, textAlign: "center", marginBottom: 12 }}>{p.title}</div>}
        <svg viewBox="0 0 560 280" width="100%" height="420">
          <line x1="40" y1="20" x2="40" y2="250" stroke={C.faint} strokeWidth="2" />
          <line x1="40" y1="250" x2="530" y2="250" stroke={C.faint} strokeWidth="2" />
          {curves.map((name) => {
            const curve = CURVES[name] ?? CURVES["O(n)"];
            const active = name === highlight;
            return (
              <path
                key={name}
                data-anim="curve"
                d={curve.d}
                fill="none"
                stroke={active ? C.primary : curve.color}
                strokeWidth={active ? 7 : 3.5}
                opacity={active ? 1 : 0.45}
              />
            );
          })}
        </svg>
        <div style={{ display: "flex", justifyContent: "center", gap: 16, flexWrap: "wrap" }}>
          {curves.map((name) => (
            <span key={name} style={{ fontFamily: F.mono, fontWeight: 700, fontSize: 22, color: name === highlight ? C.primary : C.muted }}>
              {name}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
};
