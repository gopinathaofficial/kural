import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { F } from "../fonts";
import type { SceneT } from "../timeline";
import { resolveAnchor } from "./camera";
import type { HeroT } from "./types";

type Props = Record<string, unknown>;
const str = (v: unknown): string | undefined => (typeof v === "string" && v.trim() ? v.trim() : undefined);

/** One short headline for a scene, taken from its own fields when the director gave none. */
export function heroFor(scene: SceneT, explicit?: HeroT): HeroT | null {
  if (explicit?.text) return explicit;
  const p = scene as unknown as Props;
  switch (scene.type) {
    case "stat":
      return str(p.value) ? { text: str(p.value)!, sub: str(p.label), pos: "top" } : null;
    case "keypoint":
      return str(p.term) ? { text: str(p.term)!, sub: str(p.definition), pos: "top" } : null;
    case "title":
      return str(p.headline) ? { text: str(p.headline)!, sub: str(p.sub), pos: "top" } : null;
    case "cta":
      return null;
    default:
      return str(p.title) ? { text: str(p.title)!, pos: "top" } : null;
  }
}

const norm = (s: string) => s.replace(/[^A-Za-z0-9']/g, "").toLowerCase();

/** Word-by-word headline: each word springs up in turn, the emphasised word pops in the accent colour. */
export const HeroOverlay: React.FC<{ scene: SceneT; hero: HeroT; shiftDown?: boolean }> = ({ scene, hero, shiftDown }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const from = resolveAnchor(hero.at, scene, 0.15);
  const words = hero.text.split(/\s+/);
  const emphIndex = hero.emph ? words.findIndex((w) => norm(w) === norm(hero.emph!)) : words.length - 1;
  const size = words.length === 1 && hero.text.length <= 10 ? 190 : hero.text.length <= 22 ? 104 : 76;
  const top = hero.pos === "center" ? 620 : shiftDown ? 360 : 270;
  const subA = interpolate(t, [from + words.length * 0.09, from + words.length * 0.09 + 0.4], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div
      data-qa="hero"
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        top,
        textAlign: "center",
        fontFamily: F.display,
        color: "#fff",
        textShadow: "0 4px 40px rgba(0,0,0,0.75), 0 2px 6px rgba(0,0,0,0.6)",
      }}
    >
      <div style={{ fontSize: size, fontWeight: 800, lineHeight: 1.04, letterSpacing: size > 150 ? -4 : -2, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: size * 0.22 }}>
        {words.map((w, i) => {
          const p = spring({ frame: frame - Math.round((from + i * 0.09) * fps), fps, config: { damping: 12, stiffness: 170, mass: 0.7 } });
          const hit = i === emphIndex;
          const pop = hit ? 1 + 0.12 * Math.max(0, Math.sin(Math.min(1, Math.max(0, p)) * Math.PI)) : 1;
          return (
            <span
              key={i}
              style={{
                display: "inline-block",
                opacity: Math.min(1, Math.max(0, p * 1.4)),
                transform: `translateY(${(1 - p) * 46}px) scale(${(0.9 + 0.1 * p) * pop})`,
                color: hit && words.length > 1 ? "#ffd166" : "#fff",
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      {hero.sub ? (
        <div style={{ marginTop: 22, fontSize: 44, fontWeight: 600, lineHeight: 1.2, opacity: 0.92 * subA, transform: `translateY(${(1 - subA) * 18}px)` }}>{hero.sub}</div>
      ) : null}
    </div>
  );
};
