import React from "react";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { C } from "../theme";

const CORNER: Record<string, React.CSSProperties> = {
  tl: { top: 48, left: 48 },
  tr: { top: 48, right: 48 },
  bl: { bottom: 48, left: 48 },
  br: { bottom: 48, right: 48 },
};

export const Watermark: React.FC = () => {
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  if (!brand.watermark.enabled) return null;
  const corner = CORNER[brand.watermark.position] ?? CORNER.br;
  return (
    <div
      data-qa="watermark"
      style={{
        position: "absolute",
        ...corner,
        opacity: brand.watermark.opacity,
        display: "flex",
        alignItems: "center",
        gap: 10,
        color: C.ink,
        fontFamily: fonts.display,
        fontWeight: 700,
        fontSize: 28,
        letterSpacing: -0.4,
        pointerEvents: "none",
      }}
    >
      <span
        style={{
          background: brand.colors.primary,
          color: "#fff",
          borderRadius: 10,
          padding: "4px 8px",
          fontSize: 22,
        }}
      >
        {brand.mark}
      </span>
      {brand.handle.trim() ? <span>{brand.handle}</span> : null}
    </div>
  );
};
