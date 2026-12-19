import { Player } from "@remotion/player";
import { Reel, buildDemoTimeline, DEFAULT_BRAND, BRAND_FONT_CHOICES, type BrandKit, type CaptionStyle } from "@kural/templates";
import { useEffect, useMemo, useState } from "react";
import { Button, Field, Input, Select } from "../../components/ui";

const PALETTE_KEYS = ["primary", "accent2", "ink", "bg", "card"] as const;
const POSITIONS = ["tl", "tr", "bl", "br"] as const;
const CAPTIONS: CaptionStyle[] = ["karaoke", "bold_pop", "minimal"];
const ICONS = ["globe", "server", "layers", "code", "cpu", "cloud", "database", "bolt", "terminal"];

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

function asKit(raw: Partial<BrandKit> | null): BrandKit {
  return {
    ...DEFAULT_BRAND,
    ...(raw ?? {}),
    colors: { ...DEFAULT_BRAND.colors, ...(raw?.colors ?? {}) },
    fonts: { ...DEFAULT_BRAND.fonts, ...(raw?.fonts ?? {}) },
    watermark: { ...DEFAULT_BRAND.watermark, ...(raw?.watermark ?? {}) },
    intro: { ...DEFAULT_BRAND.intro, ...(raw?.intro ?? {}) },
    outro: { ...DEFAULT_BRAND.outro, ...(raw?.outro ?? {}) },
    pillars: raw?.pillars?.length ? raw.pillars : DEFAULT_BRAND.pillars,
  };
}

export function BrandPage() {
  const [kit, setKit] = useState<BrandKit>(DEFAULT_BRAND);
  const [draft, setDraft] = useState<BrandKit>(DEFAULT_BRAND);
  const [preview, setPreview] = useState<BrandKit>(DEFAULT_BRAND);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<BrandKit>("/brand")
      .then((next) => {
        const kitNext = asKit(next);
        setKit(kitNext);
        setDraft(kitNext);
        setPreview(kitNext);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load brand"));
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => setPreview(draft), 300);
    return () => window.clearTimeout(timer);
  }, [draft]);

  const timeline = useMemo(() => buildDemoTimeline(preview), [preview]);

  const patch = (partial: Partial<BrandKit>) => setDraft((current) => asKit({ ...current, ...partial }));

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const saved = await api<BrandKit>("/brand", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: draft.name,
          handle: draft.handle,
          mark: draft.mark,
          colors: draft.colors,
          fonts: draft.fonts,
          captionStyle: draft.captionStyle,
          watermark: draft.watermark,
          intro: draft.intro,
          outro: draft.outro,
          pillars: draft.pillars,
        }),
      });
      const next = asKit(saved);
      setKit(next);
      setDraft(next);
      setPreview(next);
      setNotice(`Saved version ${next.version}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  };

  const uploadLogo = async (file: File | undefined) => {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    const result = await api<{ logo_path: string }>("/brand/logo", { method: "POST", body });
    patch({ logoPath: result.logo_path });
  };

  return (
    <section className="space-y-4">
      <div className="flex items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Brand kit</h1>
          <p className="text-sm text-zinc-500">Edits preview in the player after 300 ms. Save writes a new version.</p>
        </div>
        <Button onClick={() => void save()} disabled={busy}>
          {busy ? "Saving…" : "Save"}
        </Button>
      </div>
      {error ? <p className="text-sm text-red-300">{error}</p> : null}
      {notice ? <p className="text-sm text-emerald-300">{notice}</p> : null}
      <div className="grid gap-6 lg:grid-cols-2">
        <form className="space-y-3" onSubmit={(event) => event.preventDefault()}>
          <Field label="Name" htmlFor="brand-name">
            <Input id="brand-name" value={draft.name} onChange={(event) => patch({ name: event.target.value })} />
          </Field>
          <Field label="Handle" htmlFor="brand-handle">
            <Input id="brand-handle" value={draft.handle} onChange={(event) => patch({ handle: event.target.value })} />
          </Field>
          <Field label="Mark" htmlFor="brand-mark" hint="At most 3 characters">
            <Input
              id="brand-mark"
              maxLength={3}
              value={draft.mark}
              onChange={(event) => patch({ mark: event.target.value.slice(0, 3) })}
            />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            {PALETTE_KEYS.map((key) => (
              <Field key={key} label={key} htmlFor={`color-${key}`}>
                <Input
                  id={`color-${key}`}
                  type="color"
                  value={draft.colors[key] ?? "#000000"}
                  onChange={(event) => patch({ colors: { ...draft.colors, [key]: event.target.value } })}
                />
              </Field>
            ))}
          </div>
          <div className="grid grid-cols-3 gap-3">
            {(["sans", "display", "mono"] as const).map((slot) => (
              <Field key={slot} label={slot} htmlFor={`font-${slot}`}>
                <Select
                  id={`font-${slot}`}
                  value={draft.fonts[slot]}
                  onChange={(event) => patch({ fonts: { ...draft.fonts, [slot]: event.target.value } })}
                >
                  {BRAND_FONT_CHOICES.map((font) => (
                    <option key={font} value={font}>
                      {font}
                    </option>
                  ))}
                </Select>
              </Field>
            ))}
          </div>
          <Field label="Logo" htmlFor="brand-logo">
            <Input id="brand-logo" type="file" accept=".svg,.png,image/svg+xml,image/png" onChange={(event) => void uploadLogo(event.target.files?.[0])} />
          </Field>
          <fieldset className="space-y-1">
            <legend className="text-xs font-medium uppercase tracking-wide text-zinc-400">Caption style</legend>
            <div className="flex flex-wrap gap-3">
              {CAPTIONS.map((style) => (
                <label key={style} className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="caption"
                    checked={draft.captionStyle === style}
                    onChange={() => patch({ captionStyle: style })}
                  />
                  {style}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={draft.watermark.enabled}
              onChange={(event) => patch({ watermark: { ...draft.watermark, enabled: event.target.checked } })}
            />
            Watermark
          </label>
          <Field label="Watermark position" htmlFor="wm-pos">
            <Select
              id="wm-pos"
              value={draft.watermark.position}
              onChange={(event) =>
                patch({ watermark: { ...draft.watermark, position: event.target.value as BrandKit["watermark"]["position"] } })
              }
            >
              {POSITIONS.map((pos) => (
                <option key={pos} value={pos}>
                  {pos}
                </option>
              ))}
            </Select>
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={draft.intro.enabled}
              onChange={(event) => patch({ intro: { ...draft.intro, enabled: event.target.checked } })}
            />
            Intro sting
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={draft.outro.enabled}
              onChange={(event) => patch({ outro: { ...draft.outro, enabled: event.target.checked } })}
            />
            Outro card
          </label>
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">Pillars</p>
            {draft.pillars.map((pillar, index) => (
              <div key={pillar.key} className="grid grid-cols-3 gap-2">
                <Input
                  value={pillar.label}
                  onChange={(event) => {
                    const pillars = draft.pillars.map((item, i) => (i === index ? { ...item, label: event.target.value } : item));
                    patch({ pillars });
                  }}
                />
                <Input
                  type="color"
                  value={pillar.accent}
                  onChange={(event) => {
                    const pillars = draft.pillars.map((item, i) => (i === index ? { ...item, accent: event.target.value } : item));
                    patch({ pillars });
                  }}
                />
                <Select
                  value={pillar.icon}
                  onChange={(event) => {
                    const pillars = draft.pillars.map((item, i) => (i === index ? { ...item, icon: event.target.value } : item));
                    patch({ pillars });
                  }}
                >
                  {ICONS.map((icon) => (
                    <option key={icon} value={icon}>
                      {icon}
                    </option>
                  ))}
                </Select>
              </div>
            ))}
          </div>
          <p className="text-xs text-zinc-500">Loaded version {kit.version}</p>
        </form>
        <div className="overflow-hidden rounded-lg border border-zinc-800 bg-zinc-900">
          <Player
            component={Reel}
            inputProps={{ timeline }}
            durationInFrames={timeline.totalFrames}
            fps={timeline.fps}
            compositionWidth={timeline.width}
            compositionHeight={timeline.height}
            style={{ width: "100%", aspectRatio: "9 / 16" }}
            controls
            loop
            acknowledgeRemotionLicense
          />
        </div>
      </div>
    </section>
  );
}
