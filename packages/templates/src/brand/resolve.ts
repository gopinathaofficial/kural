import { DEFAULT_BRAND, type BrandKit, type CaptionStyle, type Pillar } from "./types";

const CAPTION_STYLES: CaptionStyle[] = ["karaoke", "bold_pop", "minimal"];

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}

function asString(value: unknown, fallback: string): string {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function asPillars(value: unknown): Pillar[] {
  if (!Array.isArray(value) || value.length === 0) return DEFAULT_BRAND.pillars;
  return value.map((item, index) => {
    const row = asRecord(item) ?? {};
    const fallback = DEFAULT_BRAND.pillars[index] ?? DEFAULT_BRAND.pillars[0];
    return {
      key: asString(row.key, fallback.key),
      label: asString(row.label, fallback.label),
      accent: asString(row.accent, fallback.accent),
      icon: asString(row.icon, fallback.icon),
    };
  });
}

/** Accept a BrandKit object, a legacy mark string, or missing meta.brand. */
export function resolveBrand(meta: { brand?: unknown; handle?: unknown; brandVersion?: unknown } | null | undefined): BrandKit {
  const raw = meta?.brand;
  const handle = typeof meta?.handle === "string" ? meta.handle : "";
  if (typeof raw === "string" && raw.trim()) {
    return { ...DEFAULT_BRAND, name: raw === "G/" ? DEFAULT_BRAND.name : raw, mark: raw.length <= 3 ? raw : DEFAULT_BRAND.mark, handle };
  }
  const obj = asRecord(raw);
  if (!obj) {
    return { ...DEFAULT_BRAND, handle };
  }
  const colors = { ...DEFAULT_BRAND.colors, ...(asRecord(obj.colors) as BrandKit["colors"] | null) };
  const fonts = { ...DEFAULT_BRAND.fonts, ...(asRecord(obj.fonts) as BrandKit["fonts"] | null) };
  const watermarkRaw = asRecord(obj.watermark);
  const introRaw = asRecord(obj.intro);
  const outroRaw = asRecord(obj.outro);
  const caption = CAPTION_STYLES.includes(obj.captionStyle as CaptionStyle)
    ? (obj.captionStyle as CaptionStyle)
    : DEFAULT_BRAND.captionStyle;
  const version =
    typeof obj.version === "number"
      ? obj.version
      : typeof meta?.brandVersion === "number"
        ? meta.brandVersion
        : DEFAULT_BRAND.version;
  return {
    ...DEFAULT_BRAND,
    id: asString(obj.id, DEFAULT_BRAND.id),
    name: asString(obj.name, DEFAULT_BRAND.name),
    handle: typeof obj.handle === "string" ? obj.handle : handle,
    mark: asString(obj.mark, DEFAULT_BRAND.mark),
    colors,
    fonts,
    logoPath: typeof obj.logoPath === "string" ? obj.logoPath : typeof obj.logo_path === "string" ? obj.logo_path : null,
    captionStyle: caption,
    watermark: {
      enabled: watermarkRaw?.enabled !== false,
      position: (["tl", "tr", "bl", "br"] as const).includes(watermarkRaw?.position as BrandKit["watermark"]["position"])
        ? (watermarkRaw?.position as BrandKit["watermark"]["position"])
        : DEFAULT_BRAND.watermark.position,
      opacity: typeof watermarkRaw?.opacity === "number" ? watermarkRaw.opacity : DEFAULT_BRAND.watermark.opacity,
    },
    intro: {
      enabled: introRaw?.enabled === true,
      duration_s: typeof introRaw?.duration_s === "number" ? introRaw.duration_s : DEFAULT_BRAND.intro.duration_s,
      sting_path: typeof introRaw?.sting_path === "string" ? introRaw.sting_path : null,
    },
    outro: {
      enabled: outroRaw?.enabled === true,
      duration_s: typeof outroRaw?.duration_s === "number" ? outroRaw.duration_s : DEFAULT_BRAND.outro.duration_s,
      sting_path: typeof outroRaw?.sting_path === "string" ? outroRaw.sting_path : null,
    },
    pillars: asPillars(obj.pillars),
    version,
    active: obj.active !== false,
  };
}

export function pillarAccent(brand: BrandKit, pillarKey?: string | null): string | null {
  if (!pillarKey) return null;
  const hit = brand.pillars.find((p) => p.key === pillarKey || p.label === pillarKey);
  return hit?.accent ?? null;
}
