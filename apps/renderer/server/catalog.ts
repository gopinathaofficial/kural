import fs from "node:fs";
import path from "node:path";

export type PatternCatalogEntry = {
  name: string;
  summary: string;
  props: string[];
};

/**
 * Hand-maintained catalog. Keys MUST match `PATTERNS` in packages/templates/src/patterns/index.ts.
 * The server checks that equality at boot.
 */
export const PATTERN_CATALOG: PatternCatalogEntry[] = [
  { name: "title", summary: "hook + headline", props: ["eyebrow", "headline", "sub", "chips", "hint"] },
  { name: "comparison", summary: "two concepts side-by-side + VS", props: ["left", "right", "vs"] },
  { name: "process", summary: "several boxes feeding one system", props: ["apps", "osLabel"] },
  { name: "threads", summary: "one process, many threads, shared memory", props: ["process", "threads", "shared", "chips", "accent"] },
  { name: "race", summary: "two threads collide on shared data", props: ["data", "left", "right"] },
  { name: "isolation", summary: "one process crashes, the other keeps going", props: ["crash", "keep"] },
  { name: "keypoint", summary: "single big takeaway", props: ["eyebrow", "term", "definition", "accent"] },
  { name: "bullets", summary: "generic list of points", props: ["title", "items"] },
  { name: "code", summary: "code editor card with an optional highlight", props: ["lang", "file", "lines", "highlight"] },
  { name: "cta", summary: "follow + handle + hashtags", props: ["kicker", "line1", "line2", "follow"] },
  { name: "diagram", summary: "nodes and edges with animated arrows", props: ["title", "nodes", "edges"] },
  { name: "steps", summary: "numbered flow of steps", props: ["title", "steps"] },
  { name: "stat", summary: "one big number with a label", props: ["value", "label", "caption", "delta"] },
  { name: "table", summary: "2-4 column comparison table", props: ["title", "columns", "rows"] },
  { name: "quiz", summary: "what's the output, then reveal", props: ["prompt", "code", "choices", "answer", "reveal"] },
  { name: "terminal", summary: "typed shell commands and output", props: ["title", "lines"] },
  { name: "complexity", summary: "Big-O curve chart with one highlight", props: ["title", "highlight", "curves"] },
  { name: "codeDiff", summary: "before and after code panes", props: ["before", "after"] },
  { name: "metaphor", summary: "procedural diagram: primitives + word-anchored tweens", props: ["title", "elements", "moves"] },
];

export function registeredPatternNames(root: string): string[] {
  const src = fs.readFileSync(
    path.join(root, "..", "..", "packages", "templates", "src", "patterns", "index.ts"),
    "utf8",
  );
  const block = src.split("export const PATTERNS")[1] ?? "";
  const body = block.split("};")[0] ?? "";
  return [...body.matchAll(/^\s+([A-Za-z][A-Za-z0-9]*):\s/gm)].map((m) => m[1]);
}

export function assertCatalogMatchesPatterns(root: string): void {
  const registered = registeredPatternNames(root);
  const catalog = PATTERN_CATALOG.map((p) => p.name);
  const missing = registered.filter((n) => !catalog.includes(n));
  const extra = catalog.filter((n) => !registered.includes(n));
  if (missing.length || extra.length || registered.length !== catalog.length) {
    throw new Error(
      `Pattern catalog drift. index.ts=[${registered.join(", ")}] catalog=[${catalog.join(", ")}] missing=${missing.join(",")} extra=${extra.join(",")}`,
    );
  }
}
