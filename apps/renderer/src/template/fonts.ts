import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadSpaceGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";

const inter = loadInter("normal", { weights: ["400", "500", "600", "700", "800"], subsets: ["latin"] });
const sg = loadSpaceGrotesk("normal", { weights: ["500", "700"], subsets: ["latin"] });
const jb = loadJetBrainsMono("normal", { weights: ["400", "500", "700"], subsets: ["latin"] });

// F.display  — headlines (Space Grotesk)
// F.sans     — body / UI / captions (Inter)
// F.mono     — labels, eyebrows, code (JetBrains Mono)
export const F = {
  display: sg.fontFamily,
  sans: inter.fontFamily,
  mono: jb.fontFamily,
} as const;
