import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Step = { label: string; text?: string };
type Props = { title?: string; steps?: Step[] };

export const StepsPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const steps = p.steps ?? [];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="title"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="step"]'), { opacity: 0, x: -28 }, { opacity: 1, x: 0, duration: 0.4, ease: E.out, stagger: 0.14 }, 0.35);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {p.title && (
        <div data-anim="title" style={{ position: "absolute", top: 310, left: 0, right: 0, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 56, color: C.ink, opacity: 0 }}>
          {p.title}
        </div>
      )}
      <div style={{ position: "absolute", top: p.title ? 410 : 340, left: 120, right: 120, display: "flex", flexDirection: "column", gap: 18 }}>
        {steps.map((step, i) => (
          <div key={i} data-anim="step" style={{ display: "flex", alignItems: "center", gap: 20, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.lg, padding: "22px 26px", boxShadow: C.shadow, opacity: 0 }}>
            <div style={{ width: 64, height: 64, borderRadius: 18, background: C.primary, color: C.onAccent, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: F.display, fontWeight: 700, fontSize: 30, flexShrink: 0 }}>
              {i + 1}
            </div>
            <div>
              <div style={{ fontFamily: F.sans, fontWeight: 800, fontSize: 32, color: C.ink }}>{step.label}</div>
              {step.text && <div style={{ marginTop: 4, fontFamily: F.sans, fontWeight: 500, fontSize: 24, color: C.muted }}>{step.text}</div>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
