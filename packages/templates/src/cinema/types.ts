export type BackdropKind = "archive" | "still" | "clip" | "gradient" | "none";
export type BackdropTreatment = "kenBurns" | "parallax" | "cutout";
export type GradeLook = "none" | "film" | "sepia" | "cool" | "dusk";
export type CameraMoveName =
  | "pushIn"
  | "pullOut"
  | "dollyZoom"
  | "orbit"
  | "crane"
  | "pan"
  | "shake"
  | "rackFocus";
export type WorldKit = "terrain" | "network" | "field" | "corridor" | "stack" | "orbit";

export type BackdropT = {
  kind: BackdropKind;
  /** Resolved asset URL or Remotion static path (set by the asset resolver). */
  src?: string;
  /** Resolved depth map (grayscale, near = bright). */
  depth?: string;
  /** Resolved subject matte (alpha png). */
  matte?: string;
  /** Archive search text or generation prompt. */
  query?: string;
  prompt?: string;
  seed?: number;
  engine?: "wan" | "ltx";
  treatment?: BackdropTreatment;
  grade?: GradeLook;
  credit?: string;
};

export type WorldT = { kit: WorldKit; params?: Record<string, unknown> };

export type CameraMoveT = {
  move: CameraMoveName;
  at?: number | string;
  dur?: number;
  amount?: number;
};

export type CueT = { at?: number | string; do: string; value?: string };

export type GradeT = { look?: GradeLook; grain?: number; vignette?: number };

export type TransitionOutT = { kind: "lightLeak" | "flash" | "whip" | "filmBurn" | "none"; hue?: number };

export type ShotT = {
  at: number | string;
  backdrop?: BackdropT;
  world?: WorldT;
  camera?: CameraMoveT[];
  grade?: GradeT;
  cut?: "flash" | "whip" | "none";
  /** Set by the renderer when the 3D world was pre-rendered to a clip. */
  worldClip?: string;
};

export type MotifT = {
  /** icon = bundled MIT Lottie icon; the others are built-in animated graphics. */
  kind?: "icon" | "curve" | "sliders" | "bars" | "counter" | "clip" | "lottie";
  /** id of a bundled MIT-licensed Lottie icon (public/lottie/<id>.json), when kind is icon. */
  icon?: string;
  /** curve: learning rate; counter/bars: the number to show, e.g. "175B". */
  value?: string;
  label?: string;
  at?: number | string;
  dur?: number;
  x?: number;
  y?: number;
  size?: number;
  color?: string;
  /** clip: a video card. `src` is a data-dir relative path (made absolute by the renderer). */
  src?: string;
  aspect?: "4:3" | "16:9" | "1:1";
  width?: number;
};

export type HeroT = { text: string; sub?: string; emph?: string; at?: number | string; pos?: "top" | "center" };

export type VisualT = {
  overlay?: "hero" | "pattern" | "none";
  shots?: ShotT[];
  motifs?: MotifT[];
  hero?: HeroT;
  backdrop?: BackdropT;
  world?: WorldT;
  camera?: CameraMoveT[];
  cues?: CueT[];
  grade?: GradeT;
  transitionOut?: TransitionOutT;
  locked?: boolean;
  /** Set by the renderer: a pre-rendered clip of the 3D world, composited instead of re-running WebGL. */
  worldClip?: string;
};
