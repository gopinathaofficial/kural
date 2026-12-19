// Design tokens — the single source of truth for the visual identity.
// `C` is mutated by applyTheme() from the reel meta so every pattern picks up
// light (default) or dark without threading colors through every component.
// Remotion renders one composition per page, so a module-level palette is safe.

export type ThemeName = "light" | "dark";

export type ThemeColors = {
  bg: string;
  grid: string;
  card: string;
  chip: string;
  border: string;
  ink: string;
  muted: string;
  faint: string;
  onAccent: string;
  primary: string;
  primarySoft: string;
  primaryBorder: string;
  amber: string;
  amberSoft: string;
  amberBorder: string;
  green: string;
  greenSoft: string;
  greenBorder: string;
  red: string;
  redSoft: string;
  redBorder: string;
  spotify: string;
  vscode: string;
  chrome: string;
  shadow: string;
  shadowLg: string;
  gridLine: string;
  glow: string;
  vignette: string;
};

export const light: ThemeColors = {
  bg: "#F6F7F9",
  grid: "#E8EAEF",
  card: "#FFFFFF",
  chip: "#EEF1F6",
  border: "#E5E7EB",
  ink: "#111827",
  muted: "#6B7280",
  faint: "#9CA3AF",
  onAccent: "#FFFFFF",
  primary: "#2E5BFF",
  primarySoft: "rgba(46,91,255,0.10)",
  primaryBorder: "rgba(46,91,255,0.34)",
  amber: "#F59E0B",
  amberSoft: "rgba(245,158,11,0.12)",
  amberBorder: "rgba(245,158,11,0.38)",
  green: "#10B981",
  greenSoft: "rgba(16,185,129,0.12)",
  greenBorder: "rgba(16,185,129,0.38)",
  red: "#EF4444",
  redSoft: "rgba(239,68,68,0.12)",
  redBorder: "rgba(239,68,68,0.40)",
  spotify: "#1ED760",
  vscode: "#3AA0F5",
  chrome: "#F59E0B",
  shadow: "0 16px 40px rgba(17,24,39,0.08)",
  shadowLg: "0 28px 64px rgba(17,24,39,0.14)",
  gridLine: "rgba(17,24,39,0.035)",
  glow: "rgba(46,91,255,0.055)",
  vignette: "rgba(17,24,39,0.05)",
};

export const dark: ThemeColors = {
  bg: "#0E1424",
  grid: "#1A2236",
  card: "#171E30",
  chip: "#222B42",
  border: "#2C3650",
  ink: "#F4F6FB",
  muted: "#A7B0C3",
  faint: "#7C869C",
  onAccent: "#FFFFFF",
  primary: "#7B96FF",
  primarySoft: "rgba(123,150,255,0.16)",
  primaryBorder: "rgba(123,150,255,0.40)",
  amber: "#F5B942",
  amberSoft: "rgba(245,185,66,0.16)",
  amberBorder: "rgba(245,185,66,0.42)",
  green: "#34D399",
  greenSoft: "rgba(52,211,153,0.16)",
  greenBorder: "rgba(52,211,153,0.42)",
  red: "#F87171",
  redSoft: "rgba(248,113,113,0.16)",
  redBorder: "rgba(248,113,113,0.44)",
  spotify: "#1ED760",
  vscode: "#3AA0F5",
  chrome: "#F59E0B",
  shadow: "0 16px 40px rgba(0,0,0,0.35)",
  shadowLg: "0 28px 64px rgba(0,0,0,0.45)",
  gridLine: "rgba(244,246,251,0.06)",
  glow: "rgba(123,150,255,0.10)",
  vignette: "rgba(0,0,0,0.28)",
};

/** Active palette. Defaults to the current light look. */
export const C: ThemeColors = { ...light };

export function resolveTheme(name?: string | null): ThemeName {
  return name === "dark" ? "dark" : "light";
}

export function applyTheme(name?: string | null): ThemeName {
  const theme = resolveTheme(name);
  Object.assign(C, theme === "dark" ? dark : light);
  return theme;
}

export const R = {
  sm: 12,
  md: 18,
  lg: 24,
  xl: 32,
  pill: 999,
} as const;

export const E = {
  out: "power3.out",
  outSoft: "power2.out",
  back: "back.out(1.7)",
  backBig: "back.out(2.2)",
  in: "power1.in",
} as const;
