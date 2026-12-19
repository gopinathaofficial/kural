import React from "react";
import { AbsoluteFill } from "remotion";
import { F } from "../fonts";
import { SlideChrome } from "./chrome";
import { HighlightedCode } from "./CodeBlock";
import { Slide } from "./Slide";
import { brandOf, type ImagePostProps } from "./types";

export const ImagePost: React.FC<ImagePostProps> = (props) => {
  const kit = brandOf(props.brand);
  const template = props.template ?? "code_card";
  if (template === "cheat_sheet") {
    const bullets = props.slide.bullets?.length ? props.slide.bullets : [props.slide.body || props.slide.title];
    const mid = Math.ceil(bullets.length / 2);
    return (
      <AbsoluteFill>
        <SlideChrome brand={kit} index={props.index} total={props.total} pillar={props.pillar}>
          <h2 style={{ fontFamily: F.display, fontSize: 42, marginTop: 0 }}>{props.slide.title}</h2>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
            {[bullets.slice(0, mid), bullets.slice(mid)].map((col, idx) => (
              <ul key={idx} style={{ fontSize: 26, lineHeight: 1.4 }}>
                {col.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ))}
          </div>
        </SlideChrome>
      </AbsoluteFill>
    );
  }
  if (template === "quote") {
    return (
      <AbsoluteFill>
        <SlideChrome brand={kit} dark>
          <blockquote style={{ fontFamily: F.display, fontSize: 52, marginTop: 120 }}>
            “{props.slide.body || props.slide.title}”
          </blockquote>
        </SlideChrome>
      </AbsoluteFill>
    );
  }
  if (template === "code_card") {
    return (
      <AbsoluteFill>
        <SlideChrome brand={kit} pillar={props.pillar}>
          <h2 style={{ fontFamily: F.display, fontSize: 40 }}>{props.slide.title}</h2>
          <div style={{ background: "#fff", borderRadius: 20, padding: 24 }}>
            <HighlightedCode
              lang={props.slide.code?.lang || "python"}
              lines={props.slide.code?.lines?.length ? props.slide.code.lines : ["pass"]}
              highlight={props.slide.code?.highlight ?? []}
              dark={false}
            />
          </div>
        </SlideChrome>
      </AbsoluteFill>
    );
  }
  return <Slide {...props} />;
};
