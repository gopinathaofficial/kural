import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { C, R } from "../theme";
import { useTimeline } from "../timeline-context";
import { PillarChip } from "./PillarChip";

/** Persistent brand bar: mark + episode title + pillar chip, handle on the right. */
export const HeaderBar: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  const { title, category } = useTimeline().meta;
  const p = Math.min(1, Math.max(0, t / 0.6));
  const ease = 1 - Math.pow(1 - p, 3);

  return (
    <div
      style={{
        position: "absolute",
        top: 84,
        left: 48,
        right: 48,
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
          maxWidth: 984,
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
            fontFamily: fonts.display,
            fontWeight: 700,
            fontSize: 28,
            letterSpacing: -1,
          }}
        >
          {brand.mark}
        </div>
        <div
          style={{
            fontFamily: fonts.display,
            fontWeight: 700,
            fontSize: 32,
            letterSpacing: 0.2,
            color: C.ink,
            whiteSpace: "nowrap",
          }}
        >
          {title}
        </div>
        <PillarChip label={category} />
        {brand.handle.trim() ? <div
          data-qa="headerHandle"
          style={{
            marginLeft: 8,
            fontFamily: fonts.mono,
            fontWeight: 700,
            fontSize: 22,
            color: C.muted,
            whiteSpace: "nowrap",
          }}
        >
          {brand.handle}
        </div> : null}
      </div>
    </div>
  );
};
