import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { F } from "../fonts";
import { C, R } from "../theme";
import { useTimeline } from "../timeline-context";

/** Persistent brand bar: mark + episode title + category tag. Fades/slides in on open. */
export const HeaderBar: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const { brand, title, category } = useTimeline().meta;
  const p = Math.min(1, Math.max(0, t / 0.6));
  const ease = 1 - Math.pow(1 - p, 3);

  return (
    <div
      style={{
        position: "absolute",
        top: 84,
        left: 0,
        right: 0,
        display: "flex",
        justifyContent: "center",
        opacity: ease,
        transform: `translateY(${(1 - ease) * -24}px)`,
      }}
    >
      <div
        data-qa="headerPill"
        style={{
          display: "flex",
          alignItems: "center",
          gap: 16,
          background: C.card,
          border: `1.5px solid ${C.border}`,
          borderRadius: R.pill,
          padding: "9px 20px 9px 10px",
          boxShadow: C.shadow,
        }}
      >
        <div
          style={{
            width: 58,
            height: 58,
            borderRadius: 16,
            background: C.primary,
            color: C.onAccent,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: F.display,
            fontWeight: 700,
            fontSize: 28,
            letterSpacing: -1,
          }}
        >
          {brand}
        </div>
        <div
          style={{
            fontFamily: F.display,
            fontWeight: 700,
            fontSize: 32,
            letterSpacing: 0.2,
            color: C.ink,
            whiteSpace: "nowrap",
          }}
        >
          {title}
        </div>
        <div
          style={{
            background: C.primarySoft,
            color: C.primary,
            fontFamily: F.mono,
            fontWeight: 700,
            fontSize: 22,
            letterSpacing: 1.2,
            padding: "7px 13px",
            borderRadius: R.pill,
            lineHeight: 1,
            whiteSpace: "nowrap",
          }}
        >
          {category}
        </div>
      </div>
    </div>
  );
};
