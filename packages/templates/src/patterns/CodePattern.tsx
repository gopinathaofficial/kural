import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { lang?: string; file?: string; lines?: string[]; highlight?: number };

export const CodePattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const lines = p.lines ?? [];
  const hl = typeof p.highlight === "number" ? p.highlight : -1;

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="editor"]'), { opacity: 0, y: 40, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.55, ease: E.out }, 0.15);
    tl.fromTo(q('[data-anim="line"]'), { opacity: 0, x: -18 }, { opacity: 1, x: 0, duration: 0.3, ease: E.out, stagger: 0.08 }, 0.45);
    if (hl >= 0) {
      tl.fromTo(q('[data-anim="hl"]'), { opacity: 0 }, { opacity: 1, duration: 0.4, ease: E.out }, 0.9);
    }
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="editor" style={{ position: "absolute", left: 110, right: 110, top: 380, borderRadius: R.xl, background: "#0F172A", boxShadow: C.shadowLg, overflow: "hidden", opacity: 0 }}>
        {/* title bar */}
        <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "18px 24px", borderBottom: "1px solid rgba(255,255,255,0.08)" }}>
          <div style={{ display: "flex", gap: 7 }}>
            <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#FF5F57" }} />
            <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#FEBC2E" }} />
            <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#28C840" }} />
          </div>
          <span style={{ fontFamily: F.mono, fontSize: 20, color: "rgba(255,255,255,0.6)" }}>{p.file ?? `${p.lang ?? "code"}.js`}</span>
        </div>
        {/* code */}
        <div style={{ padding: "26px 30px", fontFamily: F.mono, fontSize: 30, lineHeight: 1.55 }}>
          {lines.map((ln, i) => {
            const isHl = i === hl;
            return (
              <div key={i} data-anim="line" style={{ display: "flex", opacity: 0, background: isHl ? "rgba(46,91,255,0.16)" : "transparent", borderLeft: isHl ? "4px solid #5B83FF" : "4px solid transparent", padding: "2px 16px", marginLeft: -4, borderRadius: 6 }}>
                <span style={{ width: 44, color: "rgba(255,255,255,0.35)", flexShrink: 0, userSelect: "none" }}>{i + 1}</span>
                <span style={{ color: isHl ? "#9DB6FF" : "#E2E8F0", whiteSpace: "pre" }}>{ln || " "}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
