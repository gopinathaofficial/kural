import React from "react";
import { AbsoluteFill } from "remotion";
import { F } from "../fonts";
import { brandOf, type ThumbnailProps } from "./types";

export const Thumbnail: React.FC<ThumbnailProps> = ({ variant, format = "youtube", brand, faceUrl, pillar }) => {
  const kit = brandOf(brand);
  const pillarMeta = kit.pillars.find((item) => item.key === pillar) ?? kit.pillars[0];
  const accent = pillarMeta?.accent ?? kit.colors.primary;
  const layout = variant.layout;
  return (
    <AbsoluteFill style={{ background: kit.colors.ink, color: "#fff", fontFamily: F.sans }}>
      <div style={{ position: "absolute", inset: 0, background: `linear-gradient(135deg, ${accent} 0%, ${kit.colors.ink} 62%)` }} />
      {layout === "face_left" && faceUrl ? (
        <img src={faceUrl} alt="" style={{ position: "absolute", left: 0, bottom: 0, height: "100%", width: "42%", objectFit: "cover" }} />
      ) : null}
      {layout === "split" ? (
        <div style={{ position: "absolute", right: 0, top: 0, bottom: 0, width: "38%", background: accent }} />
      ) : null}
      <div
        style={{
          position: "absolute",
          left: layout === "face_left" ? "44%" : 48,
          right: layout === "split" ? "40%" : 48,
          top: format === "shorts" ? "38%" : "28%",
        }}
      >
        <div style={{ fontFamily: F.display, fontWeight: 700, fontSize: format === "shorts" ? 84 : 72, lineHeight: 1.05 }}>
          {variant.hook_text}
        </div>
      </div>
      <div style={{ position: "absolute", left: 36, top: 28, fontFamily: F.display, fontSize: 36, color: "#fff" }}>{kit.mark}</div>
    </AbsoluteFill>
  );
};
