import React from "react";
import { AbsoluteFill } from "remotion";
import { F } from "../fonts";
import { SlideChrome } from "./chrome";
import { HighlightedCode } from "./CodeBlock";
import { brandOf, type SlideProps } from "./types";

export const Slide: React.FC<SlideProps> = ({ slide, index = 0, total = 1, brand, pillar }) => {
  const kit = brandOf(brand);
  const kind = slide?.kind ?? "concept";
  return (
    <AbsoluteFill>
      <SlideChrome brand={kit} index={index} total={total} pillar={pillar} dark={kind === "cover" || kind === "cta"}>
        {slide?.imageUrl ? (
          <img
            src={slide.imageUrl}
            alt={slide.alt || slide.title}
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", opacity: 0.22 }}
          />
        ) : null}
        <SlideBody slide={slide} brandPrimary={kit.colors.primary} accent={kit.colors.accent2} />
      </SlideChrome>
    </AbsoluteFill>
  );
};

function SlideBody({
  slide,
  brandPrimary,
  accent,
}: {
  slide: SlideProps["slide"];
  brandPrimary: string;
  accent: string;
}) {
  const kind = slide?.kind ?? "concept";
  if (kind === "cover") {
    return (
      <div style={{ height: "100%", display: "flex", flexDirection: "column", justifyContent: "center" }}>
        <div style={{ width: 120, height: 12, background: brandPrimary, marginBottom: 28 }} />
        <h1 style={{ fontFamily: F.display, fontSize: 72, lineHeight: 1.05, margin: 0 }}>{slide.title}</h1>
        {slide.body ? <p style={{ fontSize: 32, marginTop: 24, opacity: 0.85 }}>{slide.body}</p> : null}
      </div>
    );
  }
  if (kind === "code") {
    return (
      <div>
        <h2 style={{ fontFamily: F.display, fontSize: 44, marginTop: 0 }}>{slide.title}</h2>
        <div style={{ background: "#fff", borderRadius: 20, padding: 28, minHeight: 420 }}>
          <HighlightedCode
            lang={slide.code?.lang || "python"}
            lines={slide.code?.lines?.length ? slide.code.lines : ["print('hello')"]}
            highlight={slide.code?.highlight ?? []}
            dark={false}
          />
        </div>
      </div>
    );
  }
  if (kind === "diagram") {
    const nodes = slide.diagram?.nodes ?? [];
    return (
      <div>
        <h2 style={{ fontFamily: F.display, fontSize: 44, marginTop: 0 }}>{slide.title}</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 18, marginTop: 24 }}>
          {nodes.map((node) => (
            <div
              key={node.id}
              style={{
                background: "#fff",
                border: `2px solid ${brandPrimary}`,
                borderRadius: 16,
                padding: "18px 24px",
                fontSize: 30,
                fontWeight: 700,
              }}
            >
              {node.label}
            </div>
          ))}
          {slide.diagram?.mermaid ? (
            <pre style={{ fontFamily: F.mono, fontSize: 20, whiteSpace: "pre-wrap" }}>{slide.diagram.mermaid}</pre>
          ) : null}
        </div>
      </div>
    );
  }
  if (kind === "compare" && slide.compare) {
    return (
      <div>
        <h2 style={{ fontFamily: F.display, fontSize: 44, marginTop: 0 }}>{slide.title}</h2>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, marginTop: 24 }}>
          {[slide.compare.left, slide.compare.right].map((side) => (
            <div key={side.title} style={{ background: "#fff", borderRadius: 18, padding: 24 }}>
              <h3 style={{ marginTop: 0, color: brandPrimary }}>{side.title}</h3>
              <ul>
                {side.items.map((item) => (
                  <li key={item} style={{ fontSize: 26, marginBottom: 8 }}>
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    );
  }
  if (kind === "stat" && slide.stat) {
    return (
      <div style={{ height: "100%", display: "flex", flexDirection: "column", justifyContent: "center" }}>
        <div style={{ fontFamily: F.display, fontSize: 120, color: brandPrimary }}>{slide.stat.value}</div>
        <div style={{ fontSize: 36 }}>{slide.stat.label}</div>
        {slide.stat.source ? <div style={{ marginTop: 12, opacity: 0.6 }}>{slide.stat.source}</div> : null}
      </div>
    );
  }
  if (kind === "quote") {
    return (
      <blockquote style={{ fontFamily: F.display, fontSize: 48, lineHeight: 1.2, margin: "80px 0 0" }}>
        “{slide.body || slide.title}”
      </blockquote>
    );
  }
  if (kind === "list" || kind === "recap") {
    return (
      <div>
        <h2 style={{ fontFamily: F.display, fontSize: 44, marginTop: 0 }}>{slide.title}</h2>
        <ol style={{ fontSize: 32, lineHeight: 1.45 }}>
          {(slide.bullets ?? []).map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ol>
      </div>
    );
  }
  if (kind === "cta") {
    return (
      <div style={{ height: "100%", display: "flex", flexDirection: "column", justifyContent: "center" }}>
        <h2 style={{ fontFamily: F.display, fontSize: 56, margin: 0 }}>{slide.title}</h2>
        <p style={{ fontSize: 32, marginTop: 24 }}>{slide.body}</p>
        <div style={{ marginTop: 32, color: accent, fontWeight: 700, fontSize: 28 }}>Save this for later</div>
      </div>
    );
  }
  return (
    <div>
      <h2 style={{ fontFamily: F.display, fontSize: 48, marginTop: 0 }}>{slide.title}</h2>
      {slide.body ? <p style={{ fontSize: 32, lineHeight: 1.4 }}>{slide.body}</p> : null}
    </div>
  );
}
