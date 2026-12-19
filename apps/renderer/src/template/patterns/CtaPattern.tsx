import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { Eyebrow } from "../primitives/Card";
import { wordLocal, type SceneT } from "../timeline";
import { useTimeline } from "../timeline-context";

type Props = { kicker?: string; line1?: string; line2?: string; follow?: string };

export const CtaPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const { handle, hashtags, brand } = useTimeline().meta;

  const followT = wordLocal(scene, "Follow").start;
  const moreT = wordLocal(scene, "more").start;
  const simpleT = wordLocal(scene, "simple").start;
  const recipesT = wordLocal(scene, "recipes").start;

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="kicker"]'), { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.05);
    tl.fromTo(q('[data-anim="line1"]'), { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.55, ease: E.out }, 0.12);
    tl.fromTo(q('[data-anim="line2"]'), { opacity: 0, y: 46, scale: 0.9, rotation: -3 }, { opacity: 1, y: 0, scale: 1, rotation: 0, duration: 0.6, ease: E.back }, 0.25);
    tl.fromTo(q('[data-anim="followBtn"]'), { opacity: 0, y: 40, scale: 0.8 }, { opacity: 1, y: 0, scale: 1, duration: 0.5, ease: E.backBig }, Math.max(0.25, followT - 0.1));
    tl.fromTo(q('[data-anim="hashtag"]'), { opacity: 0, y: 22, scale: 0.86 }, { opacity: 1, y: 0, scale: 1, duration: 0.34, ease: E.back, stagger: 0.055 }, Math.max(0.35, Math.min(simpleT || recipesT, recipesT) - 0.15));
    tl.to(scope.current, { opacity: 0, duration: 0.35, ease: E.in }, scene.duration - 0.35);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", top: 420, left: 0, right: 0, display: "flex", flexDirection: "column", alignItems: "center" }}>
        <div data-anim="kicker" style={{ opacity: 0 }}><Eyebrow>{p.kicker ?? "ONE MORE THING"}</Eyebrow></div>

        <div data-anim="line1" style={{ marginTop: 30, fontFamily: F.display, fontWeight: 700, fontSize: 108, lineHeight: 1.02, letterSpacing: -2, color: C.ink, opacity: 0 }}>{p.line1}</div>
        <div data-anim="line2" style={{ fontFamily: F.display, fontWeight: 700, fontSize: 112, lineHeight: 1.05, letterSpacing: -2, color: C.primary, opacity: 0 }}>{p.line2}</div>

        <div data-anim="followBtn" style={{ marginTop: 50, display: "flex", alignItems: "center", gap: 14, background: C.ink, color: C.onAccent, borderRadius: R.pill, padding: "12px 14px 12px 14px", boxShadow: C.shadowLg, opacity: 0 }}>
          <div style={{ width: 74, height: 74, borderRadius: "50%", background: C.primary, color: C.onAccent, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: F.display, fontWeight: 700, fontSize: 32, letterSpacing: -1.5 }}>
            {brand}
          </div>
          <span style={{ fontFamily: F.display, fontWeight: 700, fontSize: 44, letterSpacing: -0.5, paddingRight: 10 }}>{handle}</span>
          <div style={{ display: "flex", alignItems: "center", gap: 8, background: C.primary, color: C.onAccent, borderRadius: R.pill, padding: "16px 30px", fontFamily: F.sans, fontWeight: 800, fontSize: 34, letterSpacing: 0.2 }}>
            {p.follow ?? "Follow"}
          </div>
        </div>

        <div style={{ marginTop: 44, display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 14, maxWidth: 900, padding: "0 40px" }}>
          {hashtags.map((h) => (
            <span key={h} data-anim="hashtag" style={{ fontFamily: F.mono, fontWeight: 500, fontSize: 26, color: C.ink, background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.pill, padding: "11px 22px", opacity: 0, boxShadow: C.shadow }}>{h}</span>
          ))}
        </div>
      </div>
    </div>
  );
};
