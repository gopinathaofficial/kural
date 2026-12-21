# Implementation Plan — "metaphor" procedural-animation system for the kural renderer

## ▶ Task for the coding agent

You are working in the `kural` monorepo (WSL path `/home/gopinath/kural`). Implement the
"metaphor" procedural-animation system exactly as specified below.

Work in this order:
1. **Verify first** — re-read `packages/templates/src/patterns/index.ts` and
   `apps/renderer/server/catalog.ts` (and run `find packages/templates/src -type f`) to
   confirm the structure still matches this doc. The repo is under active development and
   may have drifted. If a referenced file, export, or API doesn't match what you find,
   **stop and ask** rather than guessing.
2. Follow **§2 File-by-file work** in the given order (§2.1 → §2.5).
3. Pass every item in **§5 Acceptance criteria**.
4. Commit in the order given in **§7**.

Do **not** modify anything outside the files listed in §2 (and §2.6/§7 only where noted).
Read **§0 Context** and **§6 Gotchas** carefully — they encode conventions that are easy
to get wrong.

---

> Hand-off doc for an AI coding agent (e.g. Grok 4.7). Read the **Context** and
> **Gotchas** sections first — they encode conventions that are easy to get wrong.
> Target: make `kural` produce **fresh visuals per script** instead of only reusing the
> fixed scene templates.

---

## 0. Context — how the renderer is actually organized (READ FIRST)

The Remotion code lives in the **`@kural/templates`** workspace package at:

```
packages/templates/
  src/
    index.ts            # package exports
    Reel.tsx            # Reel composition: maps scenes -> PATTERNS
    timeline.ts         # SceneT, wordLocal, TimelineT, sceneAudioSrc
    gsapScrub.ts        # useSceneTimeline
    theme.ts            # C (palette), R (radii), E (easings), applyTheme
    fonts.ts            # F = { display, sans, mono }
    icons.tsx           # Icon name="..." registry
    timeline-context.tsx# useTimeline() hook
    primitives/Card.tsx # Box, Eyebrow, Tag, NodeIcon
    patterns/           # 18 scene patterns + helpers.ts + index.ts (PATTERNS)
    footage/            # Footage b-roll layer (EDL: cuts/crops/overlays)
    brand/              # BrandKit (pillars, intro/outro sting, watermark, fonts)
    chrome/             # HeaderBar, Caption, GridBg, ProgressBar, Watermark, ...
    posts/              # static social images (Slide, ImagePost, XCard, ...)
```

`apps/renderer/` wraps it:
- `src/Root.tsx` registers Remotion compositions (`Reel`, `Footage`, `Slide`, …).
- `server/catalog.ts` has a hand-maintained `PATTERN_CATALOG` that MUST stay in sync
  with `patterns/index.ts` (the server asserts equality at boot and throws on drift).

### Exact APIs you will use (verbatim signatures)

```ts
// timeline.ts
export type WordT = { w: string; start: number; end: number };
export type SceneT = {
  id: string; type: string; start: number; duration: number;
  fromFrame: number; durationInFrames: number;
  audioFile?: string; file?: string; narration?: string;
  words: WordT[];
  [key: string]: unknown;   // <-- inline scene props are read through this index sig
};
export const wordLocal = (scene: SceneT, text: string, nth = 0): { start: number; end: number }
//   returns SCENE-LOCAL seconds; falls back to {0,0} if the word isn't found.

// gsapScrub.ts
export type Q = (selector: string) => HTMLElement[];
export function useSceneTimeline(
  scope: React.RefObject<HTMLDivElement | null>,
  duration: number,
  build: (tl: gsap.core.Timeline, q: Q, duration: number) => void,
)

// theme.ts — ALWAYS import C/R/E from here; C is mutated at render start by applyTheme().
export const C: ThemeColors;   // bg, grid, card, ink, muted, faint, primary, amber, green, red, ...
export const R: { sm:12; md:18; lg:24; xl:32; pill:999 };
export const E: { out:"power3.out"; outSoft:"power2.out"; back:"back.out(1.7)"; backBig:"back.out(2.2)"; in:"power1.in" };
export function applyTheme(name, brand, pillar): ThemeName;  // Reel.tsx calls this; you don't.

// fonts.ts
export const F = { display: string; sans: string; mono: string };

// icons.tsx
export const Icon: React.FC<{ name: string } & IconProps>;  // e.g. <Icon name="cpu" size={30} color={C.primary} />

// patterns/helpers.ts
export const accentOf = (name?: string): string;  // "primary"|"amber"|"green"|"red"|"muted"|"ink" -> C.x
export const softOf = (name?: string): string;     // returns the "Soft" tint of an accent
```

### Pattern conventions (copy these exactly)

A pattern is:

```tsx
import React, { useRef } from "react";
import { useSceneTimeline } from "../gsapScrub";
import { Icon } from "../icons";
import { F } from "../fonts";
import { C, E, R } from "../theme";
import type { SceneT } from "../timeline";

type Props = { /* the scene's inline props */ };

export const FooPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    // q('[data-anim="x"]') scopes selectors to this scene only
    tl.fromTo(q('[data-anim="x"]'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.4, ease: E.out }, 0.1);
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      <div data-anim="x" style={{ /* ... */, opacity: 0 }}>…</div>
    </div>
  );
};
```

Rules:
1. Signature `React.FC<{ scene: SceneT }>`, props read via `scene as unknown as Props`.
2. Animate **only** through `useSceneTimeline`; use `data-anim="…"` attributes + `q()`.
3. Anything that animates **in** must start `opacity: 0` inline (GSAP reveals it).
4. Theme via `C`/`E`/`R`/`F`/`accentOf`/`softOf`/`Icon`. **Never hardcode colors** — `C` is
   already the active light/dark palette by the time a pattern renders.
5. Layout contract (9:16 output, 1080×1920 @ 30fps):
   - header bar ≈ y 84, captions ≈ y 1172.
   - **keep stage content inside x 60..1020 and y 300..1080.**
6. Deterministic: no `Math.random()`, no `Date.now()` inside components.
7. Register the pattern in **two** places: `patterns/index.ts` **and**
   `apps/renderer/server/catalog.ts` (keys must match).

---

## 1. The problem this solves

The existing 18 patterns (`title`, `comparison`, `steps`, `table`, `diagram`, …) cover the
*repeatable* structure of a reel. But the best explainer reels each have a **unique visual
metaphor** (a ball rolling downhill, filaments sliding, a grid lighting up "all at once" vs
"one by one", a kernel sliding over pixels). You cannot pre-enumerate those as full scenes.

**Solution:** add a small **motion-primitive library** (tiny composable visual atoms) and
**one `metaphor` scene type** that reads a declarative JSON DSL describing which primitives
to draw and how to animate them, word-anchored to the narration. The script/LLM emits fresh
DSL per script — so visuals become data, not templates.

This complements (does not replace) the existing `footage/` layer: `footage` handles real
b-roll video clips (EDL cuts/crops/overlays); `metaphor` handles procedural diagram
animation.

---

## 2. File-by-file work

### 2.1 NEW — `packages/templates/src/primitives/metaphor.tsx`

A single file exporting small, stateless visual primitives. Each is absolutely positioned
(`left`/`top` from `x`/`y`) and carries a `data-el` id (the pattern sets it). The pattern's
GSAP timeline moves them via transforms (`x`/`y`/`scale`/`opacity`).

All primitives accept `accent?: string` (default `C.primary`) and derive text styles from `F`.

| Export | Props | Renders |
|---|---|---|
| `Ball` | `{ id, x, y, r, accent }` | filled circle at (x,y), radius r |
| `Dot` | `{ id, x, y, r, accent }` | small circle (grid cell / particle) |
| `Ring` | `{ id, x, y, r, accent, strokeWidth? }` | outlined circle (highlight/indicate) |
| `Curve` | `{ id, d, stroke?, strokeWidth?, fill? }` | `<svg><path d=…>` (loss curves, functions) |
| `Line` | `{ id, x1, y1, x2, y2, accent, dash? }` | SVG line (connector / axis) |
| `Arrow` | `{ id, x1, y1, x2, y2, accent }` | line + arrowhead (SVG `<marker>`) |
| `Axis` | `{ id, x1, y1, x2, y2, label?, accent }` | `Line` + a small axis label |
| `Box` | `{ id, x, y, w, h, accent, label? }` | bordered card (reuse `Card` Box styling) |
| `Bar` | `{ id, x, y, w, h, accent, label? }` | solid rectangle (comparison bar) |
| `Track` | `{ id, x, y, w, h, accent }` | rounded horizontal track (items slide on it) |
| `Item` | `{ id, x, y, w, h, label?, icon?, accent }` | small labeled box (thing that slides) |
| `Label` | `{ id, x, y, text, accent?, size?, weight?, mono? }` | absolutely-positioned text |
| `Counter` | `{ id, x, y, value, label?, accent?, size? }` | big number + label; number in `<span data-counter-value>` |
| `Grid` | `{ id, x, y, cols, rows, size, gap, accent }` | group of `Dot`s, each with `data-grid-cell` (for stagger) |

Implementation notes:
- The `Curve`/`Line`/`Arrow`/`Axis` SVG must set `overflow: "visible"`.
- `Grid` renders `cols*rows` dots in a `<div>`; give each dot `data-grid-cell` so the pattern
  can `tl.fromTo(q('[data-el="g"] [data-grid-cell]'), … , { stagger })`.
- `Counter` renders `<span data-counter-value>{value}</span>` so GSAP can update the number.

### 2.2 NEW — `packages/templates/src/patterns/MetaphorPattern.tsx`

The one scene type that interprets the DSL.

```ts
type Element = {
  id: string;
  kind: "ball" | "dot" | "ring" | "curve" | "line" | "arrow" | "axis" |
        "box" | "bar" | "track" | "item" | "label" | "counter" | "grid";
  [key: string]: unknown;   // kind-specific props, passed straight to the primitive
};
type Move = {
  target: string;              // element id, or "grid" id (apply to its [data-grid-cell])
  from?: Record<string, unknown>;
  to?: Record<string, unknown>;
  dur?: number;                // default 0.5
  ease?: keyof typeof E;       // default "out"
  at?: number | string;        // number = seconds; "word:xyz" = wordLocal(scene, "xyz").start
  stagger?: number;            // optional stagger (for grid cells / repeated targets)
  run?: "count";               // special: tween a number and write it into [data-counter-value]
  countFrom?: number;
  countTo?: number;
};
type Props = { title?: string; elements?: Element[]; moves?: Move[] };
```

`MetaphorPattern` logic:

1. Render `title` (if present) at top 300, `data-anim="title"`.
2. Render each element via a `kind → primitive` map; set `data-el={id}` and inline
   `opacity: 0` (see reveal rule below).
3. Build the timeline in `useSceneTimeline`:
   - `resolveAt(at)` → `typeof at === "string" && at.startsWith("word:")`
     ? `wordLocal(scene, at.slice(5)).start` : `Number(at ?? 0.1)`.
   - For each move, `const el = q(`[data-el="${target}"]`)`; if `run === "count"` use the
     counter helper; else if `from` → `tl.fromTo(el, from, {...to, duration, ease, stagger}, at)`,
     else `tl.to(el, {...to, duration, ease, stagger}, at)`.
   - If `target` is a `grid` id, also tween its `[data-grid-cell]` children instead (pass
     `stagger`).

**Reveal rule (important):** elements render with `opacity: 0`. A move with
`to: { opacity: 1 }` (with or without `from`) reveals an element. Authors are responsible
for a reveal move per element. Keep this explicit and simple.

**Counter helper** (the only non-obvious code — put it in this file):

```ts
function tweenCounter(tl: gsap.core.Timeline, el: HTMLElement, from: number, to: number,
  at: number, dur: number, ease: string, decimals = 2) {
  const num = el.querySelector<HTMLElement>("[data-counter-value]");
  if (!num) return;
  const proxy = { v: from };
  tl.to(proxy, {
    v: to, duration: dur, ease,
    onUpdate: () => { num.textContent = proxy.v.toFixed(decimals); },
  }, at);
}
```

### 2.3 EDIT — `packages/templates/src/patterns/index.ts`

Import `MetaphorPattern` and add to the `PATTERNS` map:

```ts
metaphor: MetaphorPattern,
```

### 2.4 EDIT — `apps/renderer/server/catalog.ts`

Add (keep alphabetical-ish, must match PATTERNS exactly):

```ts
{ name: "metaphor", summary: "procedural diagram: primitives + word-anchored tweens", props: ["title", "elements", "moves"] },
```

### 2.5 NEW — `apps/renderer/fixtures/patterns/metaphor.reel.json`

A minimal single-scene fixture proving the DSL. Use the gradient-descent example from §3
(ball + curve + axis + counter). Must be a valid reel doc (`{ meta, scenes: [...] }`) with
one `{ id, type: "metaphor", narration, title, elements, moves }` scene.

### 2.6 (only if the schema is enforced) — regenerate `apps/renderer/schema/reel.schema.json`

Run `make schema` (exports from `kural.reel`). If `metaphor` scene props must be in the
schema, add `elements`/`moves` as `object`/`array` (permissive) so the DSL stays flexible —
do **not** enumerate all primitive kinds in the schema.

---

## 3. DSL contract (the JSON the script/LLM emits)

```json
{
  "type": "metaphor",
  "title": "Gradient descent",
  "elements": [
    { "id": "curve", "kind": "curve", "d": "M 120 760 C 300 320, 720 320, 900 720", "stroke": "primary", "strokeWidth": 6 },
    { "id": "axisY", "kind": "axis", "x1": 120, "y1": 720, "x2": 120, "y2": 320, "label": "loss" },
    { "id": "ball", "kind": "ball", "x": 130, "y": 740, "r": 26, "accent": "primary" },
    { "id": "loss", "kind": "counter", "x": 720, "y": 340, "value": 0.9, "label": "loss", "accent": "primary", "size": 88 }
  ],
  "moves": [
    { "target": "curve", "to": { "opacity": 1 }, "dur": 0.5, "at": 0.2 },
    { "target": "axisY", "to": { "opacity": 1 }, "dur": 0.4, "at": 0.3 },
    { "target": "ball", "from": { "opacity": 0, "scale": 0.4 }, "to": { "opacity": 1, "scale": 1 }, "dur": 0.4, "ease": "back", "at": 0.5 },
    { "target": "ball", "to": { "x": 240, "y": -40 }, "dur": 0.7, "ease": "out", "at": "word:down" },
    { "target": "ball", "to": { "x": 460, "y": -10 }, "dur": 0.7, "ease": "out", "at": "word:step" },
    { "target": "loss", "run": "count", "countFrom": 0.9, "countTo": 0.05, "dur": 1.2, "at": "word:minimum" },
    { "target": "loss", "to": { "opacity": 1 }, "dur": 0.3, "at": "word:loss" }
  ]
}
```

Notes:
- Coordinates are in the 1080×1920 canvas; keep them inside x 60..1020, y 300..1080.
- `at: "word:xyz"` resolves to `wordLocal(scene, "xyz").start` (scene-local seconds).
- `to`/`from` are GSAP vars (`x`, `y`, `scale`, `opacity`, `rotation`). `x`/`y` are transform
  offsets from the element's `left`/`top`.

---

## 4. Reference mapping (so the LLM knows what to emit)

| Reel concept | DSL to emit |
|---|---|
| gradient descent | `curve` + `ball` + `axis` (loss) + `counter`, ball hops via `at:"word:…"` |
| CPU vs GPU (parallel vs sequential) | `grid` + two `label`s; sequential = `stagger` large, parallel = one `to:{opacity:1}` |
| muscle filaments sliding | two `track`s + `item`s on each; `item` tweens `x: ±Δ` while the other holds |
| CNN kernel sliding | `box` (image) + `box` (kernel) tweened `x` over it + `arrow` |
| Parquet vs JSON/CSV | three `bar`s with different widths + `label`s + a `counter` (file size) |

---

## 5. Acceptance criteria (must all pass)

1. `cd apps/renderer && npx tsc --noEmit` — clean.
2. `cd apps/renderer && npm run typecheck:server` — clean (catalog sync asserted).
3. `make schema` does not regress (if schema enforced).
4. `GET /patterns` (server) returns `metaphor`.
5. A still render of the fixture shows the gradient-descent scene:
   `cd apps/renderer && npx remotion still src/index.ts Reel out/frame.png --frame=<mid-scene>`
   — ball on the curve, counter visible.
6. `bash scripts/qa-layout.sh` reports no overflow (content x ∈ 60..1020, y < 1080).

---

## 6. Gotchas (the things that will silently break)

1. **Register in BOTH `patterns/index.ts` and `server/catalog.ts`** — the server throws on drift.
2. **`wordLocal` returns scene-local seconds** (it already subtracts `scene.start`). Don't
   subtract again.
3. **`C` is the active palette** (light/dark already applied). Never import `light`/`dark`
   directly in a pattern — read `C`.
4. **`q()` is scoped to the scene's scope div** — safe to reuse `data-anim`/`data-el` ids
   across scenes.
5. **Reveal rule**: elements are `opacity: 0` until a move reveals them. Missing reveal =
   invisible element.
6. **GSAP transform tween** on absolutely-positioned elements: tween `x`/`y` (transform), not
   `left`/`top` (cheaper, deterministic). The primitive sets `left`/`top` from its `x`/`y` prop.
7. **Counter text**: GSAP can't tween text; use the `tweenCounter` proxy helper.
8. **Determinism**: no `Math.random()`. Seeds/timing come from `scene`/word times only.
9. **SVG arrows** need `overflow: "visible"` or the arrowhead clips at the element box.
10. **Layout bounds** (x 60..1020, y 300..1080) — the numeric QA harness (`scripts/inspect-frame.mjs`)
    will catch overflow; keep to the contract to avoid a red QA run.
11. **`tsc` is strict** (`strict: true`). The `SceneT` index signature is `[key: string]: unknown`,
    so cast `scene as unknown as Props` (not `scene as Props`).

---

## 7. Build order & suggested commits

1. `feat(templates): add metaphor motion primitives` — §2.1 (primitives file, no wiring).
2. `feat(templates): add metaphor scene pattern` — §2.2 (pattern + counter helper).
3. `feat(renderer): register metaphor pattern` — §2.3 + §2.4 (index + catalog).
4. `feat(renderer): add metaphor fixture` — §2.5 (+ schema regen §2.6 if needed).
5. Verify with §5 acceptance criteria.

---

## 8. Out of scope (next workstreams, not this plan)

- **Agentic DSL generation**: extend the API's script agent so it emits `elements`/`moves`
  per scene from the narration (Python, `apps/api`). This is what makes visuals "fresh"
  automatically.
- **Manim sidecar** for LaTeX/math-heavy scenes (optional alternative renderer).
- **Lottie/Rive** import for drop-in animated illustration assets.
