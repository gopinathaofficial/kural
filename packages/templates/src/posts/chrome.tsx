import React from "react";
import { DEFAULT_BRAND, type BrandKit } from "../brand/types";
import { F } from "../fonts";

export function SlideChrome({
  brand,
  index,
  total,
  pillar,
  children,
  dark = false,
}: {
  brand?: BrandKit | null;
  index?: number;
  total?: number;
  pillar?: string | null;
  children: React.ReactNode;
  dark?: boolean;
}) {
  const kit = brand ?? DEFAULT_BRAND;
  const pillarMeta = kit.pillars.find((item) => item.key === pillar) ?? kit.pillars[0];
  const bg = dark ? kit.colors.ink : kit.colors.bg;
  const ink = dark ? "#F9FAFB" : kit.colors.ink;
  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: bg,
        color: ink,
        position: "relative",
        overflow: "hidden",
        fontFamily: F.sans,
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 36,
          left: 48,
          right: 48,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontFamily: F.display, fontWeight: 700, fontSize: 28, color: kit.colors.primary }}>
            {kit.mark}
          </span>
          {pillarMeta ? (
            <span
              style={{
                background: pillarMeta.accent,
                color: "#fff",
                borderRadius: 999,
                padding: "6px 14px",
                fontSize: 18,
                fontWeight: 700,
              }}
            >
              {pillarMeta.label}
            </span>
          ) : null}
        </div>
        {typeof index === "number" && typeof total === "number" ? (
          <span style={{ fontFamily: F.mono, fontSize: 22, opacity: 0.7 }}>
            {index + 1}/{total}
          </span>
        ) : null}
      </div>
      <div style={{ position: "absolute", inset: "110px 56px 90px" }}>{children}</div>
      <div
        style={{
          position: "absolute",
          left: 48,
          right: 48,
          bottom: 32,
          display: "flex",
          justifyContent: "space-between",
          fontFamily: F.mono,
          fontSize: 20,
          opacity: 0.75,
        }}
      >
        <span>{kit.handle}</span>
        <span>{kit.name}</span>
      </div>
    </div>
  );
}
