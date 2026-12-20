import React from "react";
import { AbsoluteFill } from "remotion";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { useTimeline } from "../timeline-context";
import { C, R } from "../theme";

export const OutroCard: React.FC = () => {
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  const pillarKey = (useTimeline().meta as { pillar?: string }).pillar;
  const pillar = brand.pillars.find((p) => p.key === pillarKey) ?? brand.pillars[0];
  const accent = pillar?.accent ?? brand.colors.primary;

  return (
    <AbsoluteFill
      data-qa="outroCard"
      style={{
        backgroundColor: brand.colors.bg,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          width: 820,
          background: C.card,
          borderRadius: 36,
          border: `2px solid ${accent}`,
          boxShadow: C.shadowLg,
          padding: "64px 48px",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 22,
        }}
      >
        <div
          style={{
            width: 96,
            height: 96,
            borderRadius: 28,
            background: accent,
            color: "#fff",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: fonts.display,
            fontWeight: 700,
            fontSize: 40,
          }}
        >
          {brand.mark}
        </div>
        <div
          data-qa="outroHandle"
          style={{
            fontFamily: fonts.display,
            fontWeight: 700,
            fontSize: 64,
            color: C.ink,
            letterSpacing: -1.5,
          }}
        >
          {brand.handle.trim() ? brand.handle : brand.name}
        </div>
        <div
          style={{
            background: accent,
            color: "#fff",
            borderRadius: R.pill,
            padding: "14px 28px",
            fontFamily: fonts.sans,
            fontWeight: 800,
            fontSize: 32,
          }}
        >
          Follow for more
        </div>
      </div>
    </AbsoluteFill>
  );
};
