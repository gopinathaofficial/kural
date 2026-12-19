import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E } from "../theme";
import { Eyebrow, Tag } from "../primitives/Card";
import type { SceneT } from "../timeline";

type Chip = { icon: string; label: string };
type Props = { eyebrow?: string; headline?: string; sub?: string; hint?: string; chips?: Chip[] };

export const TitlePattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const words = (p.headline ?? "").split(/\s+/).filter(Boolean);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="eyebrow"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.45, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="hlWord"]'), { opacity: 0, y: 44 }, { opacity: 1, y: 0, duration: 0.55, ease: E.out, stagger: 0.05 }, 0.3);
    tl.fromTo(q('[data-anim="sub"]'), { opacity: 0, scale: 0.82 }, { opacity: 1, scale: 1, duration: 0.6, ease: E.back }, 0.8);
    tl.fromTo(q('[data-anim="chip"]'), { opacity: 0, y: 34, scale: 0.8 }, { opacity: 1, y: 0, scale: 1, duration: 0.5, ease: E.back, stagger: 0.1 }, 0.95);
    tl.fromTo(q('[data-anim="hint"]'), { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.4, ease: E.outSoft }, 1.2);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", top: 340, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <div data-anim="eyebrow" style={{ opacity: 0 }}><Eyebrow>{p.eyebrow ?? ""}</Eyebrow></div>
      </div>

      <div style={{ position: "absolute", top: 440, left: 80, right: 80, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 24, rowGap: 6 }}>
        {words.map((w, i) => (
          <span key={i} data-anim="hlWord" style={{ fontFamily: F.display, fontWeight: 700, fontSize: 106, lineHeight: 1.06, letterSpacing: -2, color: C.ink, opacity: 0 }}>{w}</span>
        ))}
      </div>

      <div style={{ position: "absolute", top: 700, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <div data-anim="sub" style={{ fontFamily: F.display, fontWeight: 700, fontSize: 64, letterSpacing: -1, color: C.primary, opacity: 0, textAlign: "center", padding: "0 60px" }}>{p.sub ?? ""}</div>
      </div>

      {(p.chips?.length ?? 0) > 0 && (
        <div style={{ position: "absolute", top: 850, left: 0, right: 0, display: "flex", alignItems: "center", justifyContent: "center", gap: 22 }}>
          {p.chips!.map((c, i) => (
            <React.Fragment key={i}>
              {i > 0 && <div data-anim="chip" style={{ opacity: 0, fontFamily: F.display, fontWeight: 700, fontSize: 52, color: C.faint, marginTop: -30 }}>+</div>}
              <div data-anim="chip" style={{ opacity: 0, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
                <div style={{ width: 150, height: 150, borderRadius: 36, background: C.card, border: `1.5px solid ${C.border}`, boxShadow: C.shadow, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <Icon name={c.icon} size={64} />
                </div>
                <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 26, color: C.ink }}>{c.label}</div>
              </div>
            </React.Fragment>
          ))}
        </div>
      )}

      {p.hint && (
        <div style={{ position: "absolute", top: 1060, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <div data-anim="hint" style={{ opacity: 0 }}><Tag accent={C.primary}>{p.hint}</Tag></div>
        </div>
      )}
    </div>
  );
};
