import React from "react";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { R } from "../theme";

export const PillarChip: React.FC<{ label?: string; accent?: string }> = ({ label, accent }) => {
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  const pillar = brand.pillars.find((p) => p.label === label || p.key === label) ?? brand.pillars[0];
  const text = label ?? pillar?.label ?? "";
  const color = accent ?? pillar?.accent ?? brand.colors.primary;
  if (!text) return null;
  return (
    <div
      data-qa="pillarChip"
      style={{
        background: `${color}22`,
        color,
        fontFamily: fonts.mono,
        fontWeight: 700,
        fontSize: 22,
        letterSpacing: 1.2,
        padding: "7px 13px",
        borderRadius: R.pill,
        lineHeight: 1,
        whiteSpace: "nowrap",
      }}
    >
      {text}
    </div>
  );
};
