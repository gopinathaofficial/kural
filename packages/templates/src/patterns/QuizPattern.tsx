import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { prompt?: string; code?: string; choices?: string[]; answer?: number; reveal?: string };

export const QuizPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const choices = p.choices ?? [];
  const answer = typeof p.answer === "number" ? p.answer : 0;
  const revealAt = Math.max(1.4, scene.duration * 0.55);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="prompt"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
    tl.fromTo(q('[data-anim="code"]'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.45, ease: E.out }, 0.3);
    tl.fromTo(q('[data-anim="choice"]'), { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.35, ease: E.out, stagger: 0.1 }, 0.55);
    tl.fromTo(q('[data-anim="reveal"]'), { opacity: 0, scale: 0.86 }, { opacity: 1, scale: 1, duration: 0.4, ease: E.back }, revealAt);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="prompt" style={{ position: "absolute", top: 300, left: 80, right: 80, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 52, color: C.ink, opacity: 0 }}>
        {p.prompt ?? "What's the output?"}
      </div>
      {p.code && (
        <div data-anim="code" style={{ position: "absolute", top: 390, left: 120, right: 120, background: "#0F172A", color: "#E2E8F0", borderRadius: R.lg, padding: "22px 26px", fontFamily: F.mono, fontSize: 28, whiteSpace: "pre-wrap", opacity: 0 }}>
          {p.code}
        </div>
      )}
      <div style={{ position: "absolute", top: p.code ? 560 : 420, left: 140, right: 140, display: "flex", flexDirection: "column", gap: 14 }}>
        {choices.map((choice, i) => (
          <div key={i} data-anim="choice" style={{ background: C.card, border: `1.5px solid ${C.border}`, borderRadius: R.lg, padding: "18px 22px", fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.ink, boxShadow: C.shadow, opacity: 0 }}>
            {String.fromCharCode(65 + i)}. {choice}
          </div>
        ))}
      </div>
      <div data-anim="reveal" style={{ position: "absolute", left: 140, right: 140, top: 980, textAlign: "center", fontFamily: F.display, fontWeight: 700, fontSize: 36, color: C.green, opacity: 0 }}>
        {p.reveal ?? choices[answer] ?? ""}
      </div>
    </div>
  );
};
