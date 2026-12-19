import type { BrandKit } from "../brand/types";

export type FootageWord = {
  w: string;
  start: number;
  end: number;
  removed?: boolean;
  reason?: string | null;
};

export type FootageOverlay = {
  kind: "pattern" | "broll" | "lower_third" | "text";
  start: number;
  end: number;
  scene?: Record<string, unknown> | null;
  media_id?: string | null;
  text?: string | null;
};

export type FootageSegment = {
  src_in: number;
  src_out: number;
  zoom?: number;
  crop?: "auto" | "center" | "none";
  overlays?: FootageOverlay[];
};

export type FootageEdl = {
  media_id: string;
  output: "9x16" | "16x9" | "1x1";
  words: FootageWord[];
  segments: FootageSegment[];
  captions?: boolean;
  caption_style?: string | null;
  intro?: boolean;
  outro?: boolean;
  music?: string | null;
};

export type CropKey = { t: number; cx: number; cy: number; scale: number };

export type FootageProps = {
  src: string;
  edl: FootageEdl;
  crop: CropKey[];
  brand: BrandKit;
  words: FootageWord[];
};
