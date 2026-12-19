import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadSpaceGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { loadFont as loadManrope } from "@remotion/google-fonts/Manrope";
import { loadFont as loadSora } from "@remotion/google-fonts/Sora";
import { loadFont as loadIbmPlexSans } from "@remotion/google-fonts/IBMPlexSans";
import { loadFont as loadIbmPlexMono } from "@remotion/google-fonts/IBMPlexMono";
import type { BrandFonts } from "./types";

const weights = { weights: ["400", "500", "600", "700"] as Array<"400" | "500" | "600" | "700">, subsets: ["latin"] as ["latin"] };

const loaded = {
  Inter: loadInter("normal", weights).fontFamily,
  "Space Grotesk": loadSpaceGrotesk("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily,
  "JetBrains Mono": loadJetBrainsMono("normal", { weights: ["400", "500", "700"], subsets: ["latin"] }).fontFamily,
  Manrope: loadManrope("normal", weights).fontFamily,
  Sora: loadSora("normal", weights).fontFamily,
  "IBM Plex Sans": loadIbmPlexSans("normal", weights).fontFamily,
  "IBM Plex Mono": loadIbmPlexMono("normal", { weights: ["400", "500", "700"], subsets: ["latin"] }).fontFamily,
} as const;

export const BRAND_FONT_CHOICES = Object.keys(loaded);

export function brandFontFamily(name: string | undefined, fallback: string): string {
  if (name && name in loaded) return loaded[name as keyof typeof loaded];
  return fallback;
}

export function resolveBrandFonts(fonts: BrandFonts): { sans: string; display: string; mono: string } {
  return {
    sans: brandFontFamily(fonts.sans, loaded.Inter),
    display: brandFontFamily(fonts.display, loaded["Space Grotesk"]),
    mono: brandFontFamily(fonts.mono, loaded["JetBrains Mono"]),
  };
}
