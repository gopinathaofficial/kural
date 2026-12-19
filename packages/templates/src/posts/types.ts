import type { BrandKit } from "../brand/types";
import { DEFAULT_BRAND } from "../brand/types";

export type SlideKind =
  | "cover"
  | "concept"
  | "code"
  | "diagram"
  | "list"
  | "compare"
  | "stat"
  | "quote"
  | "recap"
  | "cta";

export type CodeBlock = {
  lang?: string;
  lines?: string[];
  highlight?: number[];
};

export type DiagramSpec = {
  mermaid?: string | null;
  nodes?: Array<{ id: string; label: string; icon?: string | null }>;
  edges?: Array<{ from: string; to: string; label?: string | null }>;
};

export type CarouselSlide = {
  kind: SlideKind;
  title: string;
  body?: string | null;
  bullets?: string[];
  code?: CodeBlock | null;
  diagram?: DiagramSpec | null;
  compare?: { left: { title: string; items: string[] }; right: { title: string; items: string[] } } | null;
  stat?: { value: string; label: string; source?: string | null } | null;
  image_prompt?: string | null;
  image_path?: string | null;
  imageUrl?: string | null;
  alt?: string;
};

export type SlideProps = {
  slide: CarouselSlide;
  index?: number;
  total?: number;
  brand?: BrandKit | null;
  pillar?: string | null;
};

export type ImagePostProps = SlideProps & {
  template?: "quote" | "code_card" | "cheat_sheet" | "stat" | "diagram";
  size?: "1080x1350" | "1080x1080";
};

export type ThumbVariant = {
  hook_text: string;
  layout: "face_left" | "big_text" | "split";
  emoji?: string | null;
  bg_prompt?: string | null;
  format?: "youtube" | "shorts";
};

export type ThumbnailProps = {
  variant: ThumbVariant;
  format?: "youtube" | "shorts";
  brand?: BrandKit | null;
  faceUrl?: string | null;
  pillar?: string | null;
};

export type StoryProps = SlideProps;

export function brandOf(brand?: BrandKit | null): BrandKit {
  return brand ?? DEFAULT_BRAND;
}
