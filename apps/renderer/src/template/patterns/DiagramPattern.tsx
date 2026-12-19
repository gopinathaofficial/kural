import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Node = { id: string; label: string; icon?: string };
type Edge = { from: string; to: string; label?: string };
type Props = { title?: string; nodes?: Node[]; edges?: Edge[] };

export const DiagramPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const nodes = p.nodes ?? [];
  const edges = p.edges ?? [];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="title"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="node"]'), { opacity: 0, y: 28, scale: 0.92 }, { opacity: 1, y: 0, scale: 1, duration: 0.45, ease: E.back, stagger: 0.12 }, 0.3);
    tl.fromTo(q('[data-anim="edge"]'), { opacity: 0, scaleY: 0.2 }, { opacity: 1, scaleY: 1, duration: 0.35, ease: E.out, stagger: 0.12 }, 0.55);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {p.title && (
        <div data-anim="title" style={{ position: "absolute", top: 300, left: 0, right: 0, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 52, color: C.ink, opacity: 0 }}>
          {p.title}
        </div>
      )}
      <div style={{ position: "absolute", top: p.title ? 390 : 340, left: 0, right: 0, display: "flex", flexDirection: "column", alignItems: "center" }}>
        {nodes.map((node, i) => {
          const edge = edges.find((e) => e.from === node.id) ?? edges[i];
          return (
            <React.Fragment key={node.id}>
              <div data-anim="node" style={{ display: "flex", alignItems: "center", gap: 16, minWidth: 420, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.lg, padding: "18px 24px", boxShadow: C.shadow, opacity: 0 }}>
                <div style={{ width: 56, height: 56, borderRadius: 16, background: C.primarySoft, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <Icon name={node.icon ?? "box"} size={30} color={C.primary} />
                </div>
                <span style={{ fontFamily: F.sans, fontWeight: 800, fontSize: 32, color: C.ink }}>{node.label}</span>
              </div>
              {i < nodes.length - 1 && (
                <div data-anim="edge" style={{ display: "flex", flexDirection: "column", alignItems: "center", padding: "8px 0", opacity: 0, transformOrigin: "top center" }}>
                  <div style={{ width: 3, height: 28, background: C.primary }} />
                  <Icon name="arrow" size={22} color={C.primary} style={{ transform: "rotate(90deg)" }} />
                  {edge?.label && <span style={{ fontFamily: F.mono, fontSize: 18, color: C.muted, marginTop: 2 }}>{edge.label}</span>}
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};
