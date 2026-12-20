import { Thumbnail } from "@remotion/player";
import { Reel, buildDemoTimeline, type BrandKit } from "@kural/templates";
import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { studio } from "../../api/studio";
import { AsyncPanel } from "../../components/Studio";

const KINDS = ["reel", "code", "comparison", "diagram", "carousel", "thumbnail"];

export function TemplatesGallery() {
  const templates = useQuery(studio.templates);
  const brand = useQuery(studio.brand);
  const [openId, setOpenId] = useState<string | null>(null);
  const kit = brand.data as BrandKit | undefined;
  const timeline = useMemo(() => kit ? buildDemoTimeline({ ...kit, handle: kit.handle || "" }) : null, [kit]);
  const rows = templates.data ?? [];
  const open = rows.find(row => row.id === openId) ?? null;

  return <section className="studio-stack">
    <h2>Templates</h2>
    <p className="meta">Previews use the saved brand kit. Missing kinds stay listed as unavailable.</p>
    <AsyncPanel query={templates} name="templates" />
    <AsyncPanel query={brand} name="brand" />
    <div className="thumb-grid">
      {KINDS.map(kind => {
        const row = rows.find(item => item.kind === kind || item.name.toLowerCase().includes(kind));
        return <article key={kind} className="media-card">
          {timeline && kind === "reel" ? <Thumbnail component={Reel} inputProps={{ timeline }} frameToDisplay={15}
            durationInFrames={timeline.totalFrames} fps={timeline.fps} compositionWidth={timeline.width}
            compositionHeight={timeline.height} style={{ width: "100%", aspectRatio: "9 / 16" }} />
            : <p className="meta">{row ? "Preview uses saved spec" : "No saved template"}</p>}
          <strong>{row?.name ?? kind}</strong>
          <span className="meta">{row ? row.kind : "Unavailable"}</span>
          {row && <button className="quiet" onClick={() => setOpenId(row.id)}>Inspect spec</button>}
        </article>;
      })}
    </div>
    {templates.data?.length === 0 && <p className="notice">No templates are stored yet.</p>}
    {open && <section className="studio-stack">
      <h3>{open.name}</h3>
      <pre className="reading">{JSON.stringify(open.spec, null, 2)}</pre>
      <button className="quiet" onClick={() => setOpenId(null)}>Close</button>
    </section>}
  </section>;
}
