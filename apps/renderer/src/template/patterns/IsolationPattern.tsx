import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import { wordLocal, type SceneT } from "../timeline";

type Node = { icon: string; label: string };
type Props = { crash?: Node; keep?: Node };

const CARD_W = 460;
const CARD_H = 560;
const CARD_TOP = 420;

export const IsolationPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const crashT = wordLocal(scene, "crash").start;
  const keepsT = wordLocal(scene, "keeps").start;
  const playingT = wordLocal(scene, "playing").start;

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    tl.fromTo(q('[data-anim="crashCard"]'), { opacity: 0, x: -80 }, { opacity: 1, x: 0, duration: 0.55, ease: E.out }, 0.15);
    tl.fromTo(q('[data-anim="keepCard"]'), { opacity: 0, x: 80 }, { opacity: 1, x: 0, duration: 0.55, ease: E.out }, 0.3);
    tl.to(q('[data-anim="crashCard"]'), { x: -10, duration: 0.06, repeat: 6, yoyo: true, ease: "none" }, Math.max(0.8, crashT - 0.05));
    tl.fromTo(q('[data-anim="xMark"]'), { opacity: 0, scale: 2.4, rotation: 20 }, { opacity: 1, scale: 1, rotation: 0, duration: 0.4, ease: E.backBig }, Math.max(0.9, crashT + 0.15));
    tl.to(q('[data-anim="crashCard"]'), { opacity: 0.55, duration: 0.4, ease: E.out }, Math.max(1.1, crashT + 0.4));
    tl.fromTo(q('[data-anim="checkMark"]'), { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.5, ease: E.backBig }, Math.max(1.1, Math.min(keepsT || playingT, playingT) - 0.1));
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {/* crashing process */}
      <div data-anim="crashCard" style={{ position: "absolute", left: 60, top: CARD_TOP, width: CARD_W, height: CARD_H, borderRadius: R.xl, background: C.card, border: `2px solid ${C.red}`, boxShadow: C.shadowLg, display: "flex", flexDirection: "column", alignItems: "center", padding: "46px 30px 30px", boxSizing: "border-box", opacity: 0 }}>
        <div style={{ width: 108, height: 108, borderRadius: 30, background: C.redSoft, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <Icon name={p.crash?.icon ?? "box"} size={64} />
        </div>
        <div style={{ marginTop: 20, fontFamily: F.sans, fontWeight: 700, fontSize: 36, color: C.ink }}>{p.crash?.label}</div>
        <div style={{ marginTop: 8, fontFamily: F.mono, fontSize: 20, color: C.muted }}>own memory</div>
        <div style={{ flex: 1 }} />
        <div style={{ background: C.redSoft, border: `1.5px solid ${C.red}`, color: C.red, borderRadius: R.pill, padding: "12px 26px", fontFamily: F.mono, fontWeight: 700, fontSize: 24, letterSpacing: 1 }}>CRASHED</div>
        <div data-anim="xMark" style={{ position: "absolute", top: 140, right: 36, opacity: 0 }}>
          <Icon name="x" size={96} color={C.red} />
        </div>
      </div>

      {/* surviving process */}
      <div data-anim="keepCard" style={{ position: "absolute", left: 600, top: CARD_TOP, width: CARD_W, height: CARD_H, borderRadius: R.xl, background: C.card, border: `2px solid ${C.green}`, boxShadow: C.shadowLg, display: "flex", flexDirection: "column", alignItems: "center", padding: "46px 30px 30px", boxSizing: "border-box", opacity: 0 }}>
        <div style={{ width: 108, height: 108, borderRadius: 30, background: C.greenSoft, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <Icon name={p.keep?.icon ?? "note"} size={64} />
        </div>
        <div style={{ marginTop: 20, fontFamily: F.sans, fontWeight: 700, fontSize: 36, color: C.ink }}>{p.keep?.label}</div>
        <div style={{ marginTop: 8, fontFamily: F.mono, fontSize: 20, color: C.muted }}>own memory</div>
        <div style={{ flex: 1 }} />
        <div style={{ background: C.greenSoft, border: `1.5px solid ${C.green}`, color: C.green, borderRadius: R.pill, padding: "12px 26px", fontFamily: F.mono, fontWeight: 700, fontSize: 24, letterSpacing: 1 }}>KEEPS PLAYING</div>
        <div data-anim="checkMark" style={{ position: "absolute", top: 140, right: 36, opacity: 0 }}>
          <Icon name="check" size={96} color={C.green} />
        </div>
      </div>
    </div>
  );
};
