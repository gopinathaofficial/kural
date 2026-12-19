import { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";
import { F } from "../fonts";

export function HighlightedCode({
  lang,
  lines,
  highlight,
  dark,
}: {
  lang: string;
  lines: string[];
  highlight: number[];
  dark: boolean;
}) {
  const [html, setHtml] = useState<string | null>(null);
  const [handle] = useState(() => delayRender("shiki-code"));

  useEffect(() => {
    let cancelled = false;
    const source = lines.join("\n");
    void (async () => {
      try {
        const { codeToHtml } = await import("shiki");
        const rendered = await codeToHtml(source, {
          lang: lang || "python",
          theme: dark ? "github-dark" : "github-light",
        });
        if (!cancelled) setHtml(rendered);
      } catch {
        if (!cancelled) setHtml(null);
      } finally {
        continueRender(handle);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [dark, handle, lang, lines]);

  if (html) {
    return (
      <div
        data-highlighted="true"
        style={{ fontFamily: F.mono, fontSize: 28, lineHeight: 1.45 }}
        dangerouslySetInnerHTML={{ __html: html }}
      />
    );
  }
  return (
    <pre style={{ fontFamily: F.mono, fontSize: 28, margin: 0 }}>
      {lines.map((line, index) => (
        <div
          key={`${index}-${line}`}
          style={{
            background: highlight.includes(index) ? "rgba(46,91,255,0.18)" : "transparent",
            color: index % 2 === 0 ? "#2E5BFF" : "#10B981",
          }}
        >
          {line || " "}
        </div>
      ))}
    </pre>
  );
}
