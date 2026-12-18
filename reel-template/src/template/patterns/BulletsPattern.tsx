import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { NodeIcon } from "../primitives/Card";
import type { SceneT } from "../timeline";

type Item = { icon?: string; label: string; text: string };
type Props = { title?: string; items?: Item[] };

export const BulletsPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const items = p.items ?? [];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="title"]'), { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.5, ease: E.out }, 0.15);
    tl.fromTo(q('[data-anim="item"]'), { opacity: 0, y: 40, x: -20 }, { opacity: 1, y: 0, x: 0, duration: 0.5, ease: E.out, stagger: 0.14 }, 0.5);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="title" style={{ position: "absolute", top: 330, left: 0, right: 0, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 64, letterSpacing: -1, color: C.ink, opacity: 0, padding: "0 60px" }}>
        {p.title}
      </div>
      <div style={{ position: "absolute", top: 470, left: 110, right: 110, display: "flex", flexDirection: "column", gap: 22 }}>
        {items.map((it, i) => (
          <div key={i} data-anim="item" style={{ display: "flex", alignItems: "center", gap: 20, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.lg, padding: "26px 28px", boxShadow: C.shadow, opacity: 0 }}>
            <NodeIcon icon={it.icon ? <Icon name={it.icon} size={36} color={C.primary} /> : <span style={{ fontFamily: F.display, fontWeight: 700, fontSize: 30, color: C.primary }}>{i + 1}</span>} size={72} radius={20} />
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <div style={{ fontFamily: F.sans, fontWeight: 800, fontSize: 30, color: C.ink }}>{it.label}</div>
              <div style={{ fontFamily: F.sans, fontWeight: 500, fontSize: 24, color: C.muted, lineHeight: 1.3 }}>{it.text}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
