import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Line = { prompt?: string; text: string };
type Props = { title?: string; lines?: Line[] };

export const TerminalPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const lines = p.lines ?? [];

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="term"]'), { opacity: 0, y: 32, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.5, ease: E.out }, 0.12);
    tl.fromTo(q('[data-anim="line"]'), { opacity: 0, x: -12 }, { opacity: 1, x: 0, duration: 0.28, ease: E.out, stagger: 0.16 }, 0.4);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="term" style={{ position: "absolute", left: 90, right: 90, top: 380, borderRadius: R.xl, background: "#0F172A", boxShadow: C.shadowLg, overflow: "hidden", opacity: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "16px 22px", borderBottom: "1px solid rgba(255,255,255,0.08)" }}>
          <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#FF5F57" }} />
          <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#FEBC2E" }} />
          <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#28C840" }} />
          <span style={{ marginLeft: 8, fontFamily: F.mono, fontSize: 20, color: "rgba(255,255,255,0.6)" }}>{p.title ?? "terminal"}</span>
        </div>
        <div style={{ padding: "24px 28px 28px", fontFamily: F.mono, fontSize: 28, lineHeight: 1.55 }}>
          {lines.map((line, i) => (
            <div key={i} data-anim="line" style={{ opacity: 0, color: line.prompt ? "#E2E8F0" : "#94A3B8" }}>
              {line.prompt ? <span style={{ color: "#7B96FF" }}>{line.prompt} </span> : null}
              {line.text}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
