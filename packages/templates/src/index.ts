export { Reel } from "./Reel";
export { WorldShot } from "./cinema/SceneFrame";
export { PATTERNS, type PatternComponent } from "./patterns";
export { TimelineProvider, useTimeline } from "./timeline-context";
export { applyTheme, C, type ThemeColors, type ThemeName } from "./theme";
export type { ReelProps, SceneT, TimelineT } from "./timeline";
export { DEFAULT_BRAND, DEFAULT_PILLARS, type BrandKit, type CaptionStyle, type Pillar } from "./brand/types";
export { BrandProvider, useBrand } from "./brand/BrandContext";
export { resolveBrand } from "./brand/resolve";
export { buildDemoTimeline } from "./brand/demoTimeline";
export { BRAND_FONT_CHOICES } from "./brand/fonts";
export { HeaderBar } from "./chrome/HeaderBar";
export { Caption } from "./chrome/Caption";
export { Watermark } from "./chrome/Watermark";
export { IntroSting } from "./chrome/IntroSting";
export { OutroCard } from "./chrome/OutroCard";
export { PillarChip } from "./chrome/PillarChip";
export { GridBg } from "./chrome/GridBg";
// --- ws:D ---
export { Footage, footageDurationFrames } from "./footage/Footage";
export { buildPreviewTimeline } from "./timeline/preview";
export { remapWords, edlDuration, outputSize } from "./footage/remap";
export type { FootageProps, FootageEdl, CropKey } from "./footage/types";
// --- end ws:D ---
// --- ws:E ---
export { ImagePost, Slide, Story, Thumbnail, XCard } from "./posts";
export type { CarouselSlide, ImagePostProps, SlideProps, ThumbnailProps, ThumbVariant } from "./posts";
// --- end ws:E ---
