import React from "react";
import { AbsoluteFill } from "remotion";
import { F } from "../fonts";
import { brandOf, type SlideProps } from "./types";

export const XCard: React.FC<SlideProps> = ({ slide, brand }) => {
  const kit = brandOf(brand);
  return (
    <AbsoluteFill style={{ background: kit.colors.ink, color: "#fff", padding: 64, fontFamily: F.sans }}>
      <div style={{ color: kit.colors.primary, fontFamily: F.display, fontSize: 36 }}>{kit.mark}</div>
      <h1 style={{ fontFamily: F.display, fontSize: 64, lineHeight: 1.1, marginTop: 48 }}>{slide.title}</h1>
      {slide.body ? <p style={{ fontSize: 32, opacity: 0.85 }}>{slide.body}</p> : null}
      <div style={{ position: "absolute", bottom: 48, left: 64, fontFamily: F.mono }}>{kit.handle}</div>
    </AbsoluteFill>
  );
};
