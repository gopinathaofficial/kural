import type { Scene } from "./useReel";

type FieldSchema = {
  type?: string;
  enum?: unknown[];
  properties?: Record<string, FieldSchema>;
  items?: FieldSchema;
};

const ICON: FieldSchema = { type: "string" };
const TEXT: FieldSchema = { type: "string" };

const STYLE_FIELDS: Record<string, Record<string, FieldSchema>> = {
  title: {
    eyebrow: TEXT, headline: TEXT, sub: TEXT, hint: TEXT,
    chips: { type: "array", items: { type: "object", properties: { icon: ICON, label: TEXT } } },
  },
  comparison: {
    vs: TEXT,
    left: { type: "object" },
    right: { type: "object" },
  },
  process: {
    osLabel: TEXT,
    apps: { type: "array", items: { type: "object", properties: { icon: ICON, label: TEXT, accent: TEXT } } },
  },
  threads: {
    process: { type: "object" },
    threads: { type: "array", items: { type: "object", properties: { icon: ICON, label: TEXT } } },
    shared: TEXT, accent: TEXT,
    chips: { type: "array", items: { type: "object", properties: { icon: ICON, label: TEXT } } },
  },
  race: { data: TEXT, left: TEXT, right: TEXT },
  isolation: { crash: { type: "object" }, keep: { type: "object" } },
  keypoint: { eyebrow: TEXT, term: TEXT, definition: TEXT, accent: TEXT },
  bullets: {
    title: TEXT,
    items: { type: "array", items: { type: "object", properties: { icon: ICON, label: TEXT, text: TEXT } } },
  },
  code: { lang: TEXT, file: TEXT, lines: { type: "array" }, highlight: { type: "number" } },
  cta: { kicker: TEXT, line1: TEXT, line2: TEXT, follow: TEXT },
  diagram: {
    title: TEXT,
    nodes: { type: "array", items: { type: "object", properties: { id: TEXT, label: TEXT, icon: ICON } } },
    edges: { type: "array" },
  },
  steps: {
    title: TEXT,
    steps: { type: "array", items: { type: "object", properties: { label: TEXT, text: TEXT } } },
  },
  stat: { value: TEXT, label: TEXT, delta: TEXT },
  table: { title: TEXT, columns: { type: "array" }, rows: { type: "array" } },
  quiz: { prompt: TEXT, code: TEXT, choices: { type: "array" }, answer: { type: "number" }, reveal: TEXT },
  terminal: {
    title: TEXT,
    lines: { type: "array", items: { type: "object", properties: { prompt: TEXT, text: TEXT } } },
  },
  complexity: { title: TEXT, highlight: TEXT, curves: { type: "array" } },
  codeDiff: { before: { type: "object" }, after: { type: "object" } },
  metaphor: { title: TEXT, elements: { type: "array" }, moves: { type: "array" } },
};

const REQUIRED: Record<string, string[]> = {
  title: ["headline"],
  comparison: ["left", "right"],
  process: ["apps"],
  threads: ["process", "threads"],
  isolation: ["crash", "keep"],
  keypoint: ["term", "definition"],
  bullets: ["title", "items"],
  code: ["lines"],
  cta: ["line1", "line2"],
  diagram: ["nodes"],
  steps: ["steps"],
  stat: ["value", "label"],
  table: ["columns", "rows"],
  quiz: ["prompt"],
  terminal: ["lines"],
  codeDiff: ["before", "after"],
  metaphor: ["elements"],
};

function missing(value: unknown): boolean {
  if (value == null) return true;
  if (typeof value === "string") return !value.trim();
  if (Array.isArray(value)) return value.length === 0;
  if (typeof value === "object") return Object.keys(value).length === 0;
  return false;
}

export function blankScene(type: string, id: string): Scene {
  const base = { id, type, narration: "", tail_s: 0.5 };
  switch (type) {
    case "title":
      return { ...base, eyebrow: "", headline: "New title", sub: "", chips: [] };
    case "comparison":
      return {
        ...base, vs: "VS",
        left: { title: "Left", rows: [{ icon: "box", label: "Point" }] },
        right: { title: "Right", rows: [{ icon: "box", label: "Point" }] },
      };
    case "process":
      return { ...base, osLabel: "Operating System", apps: [{ icon: "box", label: "App" }] };
    case "threads":
      return {
        ...base,
        process: { icon: "cpu", label: "Process" },
        threads: [{ icon: "layers", label: "Thread" }],
        shared: "shared memory", chips: [],
      };
    case "race":
      return { ...base, data: "count = 5", left: "Thread A", right: "Thread B" };
    case "isolation":
      return { ...base, crash: { icon: "x", label: "Crash" }, keep: { icon: "check", label: "Keep going" } };
    case "keypoint":
      return { ...base, eyebrow: "KEY TAKEAWAY", term: "Key point", definition: "Add the takeaway.", accent: "primary" };
    case "bullets":
      return { ...base, title: "Points", items: [{ icon: "check", label: "Point", text: "Add the detail." }] };
    case "code":
      return { ...base, lang: "text", lines: ["// code"] };
    case "cta":
      return { ...base, kicker: "ONE MORE THING", line1: "Follow", line2: "for more", follow: "Follow" };
    case "diagram":
      return { ...base, title: "", nodes: [{ id: "n1", label: "Node", icon: "box" }], edges: [] };
    case "steps":
      return { ...base, title: "", steps: [{ label: "Step 1", text: "Add the detail." }] };
    case "stat":
      return { ...base, value: "1", label: "Label" };
    case "table":
      return { ...base, title: "", columns: ["A", "B"], rows: [["", ""]] };
    case "quiz":
      return { ...base, prompt: "What happens next?", code: "", choices: [], answer: 0, reveal: "" };
    case "terminal":
      return { ...base, title: "bash", lines: [{ prompt: "$", text: "echo hello" }] };
    case "complexity":
      return { ...base, title: "", highlight: "O(1)", curves: ["O(1)", "O(log n)", "O(n)", "O(n²)"] };
    case "codeDiff":
      return { ...base, before: { lines: ["before"] }, after: { lines: ["after"] } };
    case "metaphor":
      return {
        ...base,
        title: "Metaphor",
        elements: [{ id: "label", kind: "label", x: 140, y: 520, text: "Add a metaphor" }],
        moves: [{ target: "label", to: { opacity: 1 }, dur: 0.4, at: 0.2 }],
      };
    default:
      return base;
  }
}

export function sceneStyleSchema(scene: Scene): Record<string, FieldSchema> {
  const known = STYLE_FIELDS[scene.type] ?? {};
  const extra = Object.fromEntries(
    Object.entries(scene)
      .filter(([key]) => !(key in known))
      .map(([key, value]) => [key, { type: typeof value }]),
  );
  return { ...known, visual: { type: "object" }, ...extra };
}

export function reelIssues(doc: { scenes: Scene[] }): string[] {
  const issues: string[] = [];
  const { scenes } = doc;
  if (scenes.length < 5 || scenes.length > 10) {
    issues.push(`A reel needs 5 to 10 scenes; this draft has ${scenes.length}.`);
  }
  if (scenes[0]?.type !== "title") issues.push("The first scene must be a title.");
  if (scenes.at(-1)?.type !== "cta") issues.push("The last scene must be a CTA.");
  scenes.forEach((scene, index) => {
    const label = `Scene ${index + 1} (${scene.id}, ${scene.type})`;
    if (!(scene.type in STYLE_FIELDS)) issues.push(`${label} uses an unknown pattern.`);
    for (const field of REQUIRED[scene.type] ?? []) {
      if (missing(scene[field])) issues.push(`${label} is missing ${field}.`);
    }
    if (scene.type === "comparison") {
      for (const side of ["left", "right"] as const) {
        const value = scene[side];
        if (!value || typeof value !== "object" || missing((value as { title?: unknown }).title)) {
          issues.push(`${label} is missing ${side}.title.`);
        }
      }
    }
  });
  return issues;
}
