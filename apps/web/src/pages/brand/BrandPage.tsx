import { Player } from "@remotion/player";
import { Reel, buildDemoTimeline, DEFAULT_BRAND, BRAND_FONT_CHOICES, type BrandKit, type CaptionStyle } from "@kural/templates";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { request } from "../../api/http";
import { studio } from "../../api/studio";
import { AsyncPanel, PageHeader } from "../../components/Studio";

const PALETTE_KEYS = ["primary", "accent2", "ink", "bg", "card"] as const;
const POSITIONS = ["tl", "tr", "bl", "br"] as const;
const CAPTIONS: CaptionStyle[] = ["karaoke", "bold_pop", "minimal"];

function asKit(raw: Partial<BrandKit> | null): BrandKit {
  return {
    ...DEFAULT_BRAND,
    ...(raw ?? {}),
    handle: raw?.handle ?? "",
    colors: { ...DEFAULT_BRAND.colors, ...(raw?.colors ?? {}) },
    fonts: { ...DEFAULT_BRAND.fonts, ...(raw?.fonts ?? {}) },
    watermark: { ...DEFAULT_BRAND.watermark, ...(raw?.watermark ?? {}) },
    intro: { ...DEFAULT_BRAND.intro, ...(raw?.intro ?? {}) },
    outro: { ...DEFAULT_BRAND.outro, ...(raw?.outro ?? {}) },
    pillars: raw?.pillars?.length ? raw.pillars : DEFAULT_BRAND.pillars,
  };
}

export function BrandPage() {
  const client = useQueryClient();
  const brand = useQuery(studio.brand);
  const loaded = brand.data ? asKit(brand.data as Partial<BrandKit>) : null;
  const [draft, setDraft] = useState<BrandKit | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const kit = draft ?? loaded;

  const timeline = useMemo(() => kit ? buildDemoTimeline({ ...kit, handle: kit.handle || "" }) : null, [kit]);
  const patch = (partial: Partial<BrandKit>) => setDraft(current => asKit({ ...(current ?? loaded ?? { ...DEFAULT_BRAND, handle: "" }), ...partial }));

  async function save() {
    if (!draft) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await request("/brand", {
        method: "PATCH",
        body: JSON.stringify({
          name: draft.name, handle: draft.handle, mark: draft.mark, colors: draft.colors, fonts: draft.fonts,
          captionStyle: draft.captionStyle, watermark: draft.watermark, intro: draft.intro, outro: draft.outro, pillars: draft.pillars,
        }),
      }) as BrandKit;
      const next = asKit(saved);
      setDraft(next);
      setNotice(`Saved version ${next.version}`);
      void client.invalidateQueries({ queryKey: ["brand"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed. The working copy is intact.");
    } finally {
      setBusy(false);
    }
  }

  async function uploadLogo(file: File | undefined) {
    if (!file) return;
    setError("");
    try {
      const body = new FormData();
      body.append("file", file);
      const result = await request("/brand/logo", { method: "POST", body }) as { logo_path?: string };
      if (!result.logo_path) throw new Error("Logo upload did not return a path.");
      patch({ logoPath: result.logo_path });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Logo upload failed.");
    }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Brand" action={<button className="control primary" disabled={busy || !draft} onClick={() => void save()}>{busy ? "Saving…" : "Save"}</button>} />
    <AsyncPanel query={brand} name="brand">
      {error && <p role="alert" className="failure">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {kit && <div className="brand-layout">
        <form className="studio-stack" onSubmit={event => event.preventDefault()}>
          <label>Name<input value={kit.name} onChange={event => patch({ name: event.target.value })} /></label>
          <label>Handle<input value={kit.handle} placeholder="Optional" onChange={event => patch({ handle: event.target.value })} /></label>
          <p className="meta">A blank handle is allowed. Previews will not invent one.</p>
          <label>Mark<input maxLength={3} value={kit.mark} onChange={event => patch({ mark: event.target.value.slice(0, 3) })} /></label>
          <div className="list-filters">{PALETTE_KEYS.map(key =>
            <label key={key}>{key}<input type="color" value={kit.colors[key] ?? "#000000"}
              onChange={event => patch({ colors: { ...kit.colors, [key]: event.target.value } })} /></label>)}</div>
          <div className="list-filters">{(["sans", "display", "mono"] as const).map(slot =>
            <label key={slot}>{slot}<select value={kit.fonts[slot]} onChange={event => patch({ fonts: { ...kit.fonts, [slot]: event.target.value } })}>
              {BRAND_FONT_CHOICES.map(font => <option key={font} value={font}>{font}</option>)}
            </select></label>)}</div>
          <label>Logo<input type="file" accept=".svg,.png,image/svg+xml,image/png" onChange={event => void uploadLogo(event.target.files?.[0])} /></label>
          <fieldset className="studio-stack"><legend>Caption style</legend>
            {CAPTIONS.map(style => <label key={style} className="action-row">
              <input type="radio" name="caption" checked={kit.captionStyle === style} onChange={() => patch({ captionStyle: style })} />{style}
            </label>)}</fieldset>
          <label className="action-row"><input type="checkbox" checked={kit.watermark.enabled}
            onChange={event => patch({ watermark: { ...kit.watermark, enabled: event.target.checked } })} />Watermark</label>
          <label>Watermark position<select value={kit.watermark.position}
            onChange={event => patch({ watermark: { ...kit.watermark, position: event.target.value as BrandKit["watermark"]["position"] } })}>
            {POSITIONS.map(pos => <option key={pos} value={pos}>{pos}</option>)}
          </select></label>
          <p className="meta">Loaded version {loaded?.version ?? "unavailable"}</p>
        </form>
        <div className="brand-preview">
          {timeline ? <Player component={Reel} inputProps={{ timeline }} durationInFrames={timeline.totalFrames}
            fps={timeline.fps} compositionWidth={timeline.width} compositionHeight={timeline.height}
            style={{ width: "100%", aspectRatio: "9 / 16" }} controls loop acknowledgeRemotionLicense />
            : <p className="meta">Preview waits for the saved brand kit.</p>}
        </div>
      </div>}
    </AsyncPanel>
  </section>;
}
