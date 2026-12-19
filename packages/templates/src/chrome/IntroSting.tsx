import React from "react";
import { AbsoluteFill, Audio, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { useBrand } from "../brand/BrandContext";
import { resolveBrandFonts } from "../brand/fonts";
import { isRemoteSrc } from "../timeline";
import { C } from "../theme";

function stingSrc(path: string): string {
  return isRemoteSrc(path) ? path : staticFile(path);
}

export const IntroSting: React.FC = () => {
  const brand = useBrand();
  const fonts = resolveBrandFonts(brand.fonts);
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const scale = 0.72 + 0.28 * Math.min(1, p * 1.6);
  const wipe = Math.min(1, p * 1.4);
  void fps;

  return (
    <AbsoluteFill
      data-qa="introSting"
      style={{
        backgroundColor: brand.colors.bg,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          width: 220,
          height: 220,
          borderRadius: 48,
          background: brand.colors.primary,
          color: "#fff",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: fonts.display,
          fontWeight: 700,
          fontSize: 84,
          letterSpacing: -3,
          transform: `scale(${scale})`,
          clipPath: `inset(0 ${Math.round((1 - wipe) * 100)}% 0 0)`,
          boxShadow: C.shadowLg,
        }}
      >
        {brand.mark}
      </div>
      {brand.intro.sting_path ? <Audio src={stingSrc(brand.intro.sting_path)} /> : null}
    </AbsoluteFill>
  );
};
