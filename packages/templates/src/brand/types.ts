/** Brand kit contract shared by renderer, web, and later workstreams. */

export type CaptionStyle = "karaoke" | "bold_pop" | "minimal";

export type Pillar = {
  key: string;
  label: string;
  accent: string;
  icon: string;
};

export type BrandColors = {
  primary: string;
  accent2: string;
  ink: string;
  bg: string;
  card: string;
  [key: string]: string;
};

export type BrandFonts = {
  sans: string;
  display: string;
  mono: string;
};

export type BrandWatermark = {
  enabled: boolean;
  position: "tl" | "tr" | "bl" | "br";
  opacity: number;
};

export type BrandSting = {
  enabled: boolean;
  duration_s: number;
  sting_path: string | null;
};

export type BrandKit = {
  id: string;
  name: string;
  handle: string;
  mark: string;
  colors: BrandColors;
  fonts: BrandFonts;
  logoPath: string | null;
  captionStyle: CaptionStyle;
  watermark: BrandWatermark;
  intro: BrandSting;
  outro: BrandSting;
  pillars: Pillar[];
  version: number;
  active: boolean;
};

export const DEFAULT_PILLARS: Pillar[] = [
  { key: "frontend", label: "Frontend", accent: "#2E5BFF", icon: "globe" },
  { key: "backend", label: "Backend", accent: "#10B981", icon: "server" },
  { key: "system_design", label: "System Design", accent: "#8B5CF6", icon: "layers" },
  { key: "dsa", label: "DSA", accent: "#F59E0B", icon: "code" },
  { key: "ai_ml", label: "AI/ML", accent: "#EC4899", icon: "cpu" },
  { key: "infra", label: "Infra/DevOps", accent: "#0EA5E9", icon: "cloud" },
  { key: "databases", label: "Databases", accent: "#EF4444", icon: "database" },
];

export const DEFAULT_BRAND: BrandKit = {
  id: "default",
  name: "Gopinath",
  handle: "@gopinath",
  mark: "G/",
  colors: {
    primary: "#2E5BFF",
    accent2: "#10B981",
    ink: "#111827",
    bg: "#F6F7F9",
    card: "#FFFFFF",
  },
  fonts: {
    sans: "Inter",
    display: "Space Grotesk",
    mono: "JetBrains Mono",
  },
  logoPath: null,
  captionStyle: "karaoke",
  watermark: { enabled: true, position: "br", opacity: 0.35 },
  intro: { enabled: false, duration_s: 0.8, sting_path: null },
  outro: { enabled: false, duration_s: 1.2, sting_path: null },
  pillars: DEFAULT_PILLARS,
  version: 1,
  active: true,
};
