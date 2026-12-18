// Design tokens — the single source of truth for the visual identity.
// Change these to rebrand every reel built on this template.

export const C = {
  // surfaces
  bg: "#F6F7F9",
  grid: "#E8EAEF",
  card: "#FFFFFF",
  chip: "#EEF1F6",
  border: "#E5E7EB",

  // ink
  ink: "#111827",
  muted: "#6B7280",
  faint: "#9CA3AF",
  onAccent: "#FFFFFF",

  // accents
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

  // brand (kept for real app icons)
  spotify: "#1ED760",
  vscode: "#3AA0F5",
  chrome: "#F59E0B",

  // elevation
  shadow: "0 16px 40px rgba(17,24,39,0.08)",
  shadowLg: "0 28px 64px rgba(17,24,39,0.14)",
} as const;

export const R = {
  sm: 12,
  md: 18,
  lg: 24,
  xl: 32,
  pill: 999,
} as const;

// easing presets, kept consistent across every animation in the template
export const E = {
  out: "power3.out",
  outSoft: "power2.out",
  back: "back.out(1.7)",
  backBig: "back.out(2.2)",
  in: "power1.in",
} as const;
