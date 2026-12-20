import { Player } from "@remotion/player";
import { Footage, footageDurationFrames, outputSize, remapWords, type FootageEdl } from "@kural/templates";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useBlocker, useNavigate, useOutletContext, useParams } from "react-router";
import { request } from "../../api/http";
import { studio, type EditRender, type MediaItem } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { paths } from "../../nav";
import "../editor/editor.css";

type Word = { w: string; start: number; end: number; removed?: boolean; reason?: string | null };
type EditOut = {
  id: string; media_id: string; asset_id?: string | null; version: number; status: string;
  edl: FootageEdl; crop_plan?: { keys?: Array<{ t: number; cx: number; cy: number; scale: number }> } | null;
  proxy_url: string; original_url?: string; project_id?: string | null; output_url?: string | null;
  export?: EditRender;
  stats: { original_s: number; edited_s: number; removed: Record<string, number> };
};
type Clip = { start: number; end: number; title: string; hook: string; score: number };

async function loadEdit(id: string) {
  const value = await request(`/edits/${encodeURIComponent(id)}`);
  if (!value || typeof value !== "object" || (value as EditOut).id !== id) throw new Error("Edit not found.");
  return value as EditOut;
}

export function AutoEdit() {
  const { mediaId, editId } = useParams();
  const navigate = useNavigate();
  const { header } = useOutletContext<{ header: HTMLDivElement | null }>();
  const media = useQuery(studio.media());
  const brand = useQuery(studio.brand);
  const editQuery = useQuery({ queryKey: ["edit", editId], queryFn: () => loadEdit(editId!), enabled: !!editId });
  if (editId) {
    if (!editQuery.data) return <AsyncPanel page query={editQuery} name="Edit" />;
    return <EditFrame key={editQuery.data.id} initial={editQuery.data} brand={brand.data} header={header} />;
  }
  return <StartEdit mediaId={mediaId} items={media.data} pending={media.isPending} error={media.error}
    refetch={() => media.refetch()} onStarted={id => void navigate(`/autoedit/edit/${encodeURIComponent(id)}`)} />;
}

function StartEdit({ mediaId, items, pending, error, refetch, onStarted }: {
  mediaId?: string; items?: MediaItem[]; pending: boolean; error: Error | null;
  refetch: () => Promise<unknown>; onStarted: (id: string) => void;
}) {
  const [output, setOutput] = useState<"9x16" | "16x9" | "1x1">("9x16");
  const [fail, setFail] = useState("");
  const [busy, setBusy] = useState(false);
  const rows = (items ?? []).filter(item => item.kind === "video" || item.kind === "audio")
    .filter(item => !mediaId || item.id === mediaId);
  async function start(id: string) {
    setBusy(true); setFail("");
    try {
      const payload = await request("/edits", { method: "POST", body: JSON.stringify({ media_id: id, output }) }) as EditOut;
      if (!payload?.id) throw new Error("The edit was not created.");
      onStarted(payload.id);
    } catch (err) {
      setFail(err instanceof Error ? err.message : "Could not start this edit.");
    } finally {
      setBusy(false);
    }
  }
  return <section className="work-page studio-stack">
    <PageHeader title="Auto-Edit" />
    <p className="meta">Starting an edit copies a working cut list. Original footage stays untouched.</p>
    <label>Output<select value={output} onChange={event => setOutput(event.target.value as typeof output)}>
      <option value="9x16">9:16</option><option value="16x9">16:9</option><option value="1x1">1:1</option>
    </select></label>
    {fail && <p role="alert" className="failure">{fail}</p>}
    {error && <p role="alert" className="failure">Could not load footage: {error.message}
      <button className="quiet" onClick={() => void refetch()}>Retry</button></p>}
    {pending && <p role="status">Loading footage…</p>}
    {mediaId && items && !rows.length && <p className="notice">This file cannot be edited. Choose video or audio from the library.</p>}
    {!mediaId && items?.length === 0 && <p className="notice">Import footage in the library before starting an edit. <Link className="quiet" to={paths.library}>Open library</Link></p>}
    {rows.map(item => <div key={item.id} className="home-row">
      <span className="row-title">{item.filename}</span>
      <span className="meta">{item.kind}</span>
      <button className="control primary" disabled={busy} onClick={() => void start(item.id)}>Start edit</button>
    </div>)}
  </section>;
}

function EditFrame({ initial, brand, header }: {
  initial: EditOut; brand?: Record<string, unknown>; header: HTMLDivElement | null;
}) {
  const client = useQueryClient();
  const [saved, setSaved] = useState(initial);
  const [edl, setEdl] = useState(initial.edl);
  const [selection, setSelection] = useState<number[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [clips, setClips] = useState<Clip[] | null>(null);
  const dirty = JSON.stringify(edl) !== JSON.stringify(saved.edl);
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    (dirty || saving) && currentLocation.pathname !== nextLocation.pathname);
  const wordsOut = useMemo(() => remapWords(edl), [edl]);
  const size = outputSize(edl.output);
  const frames = footageDurationFrames(edl, 30);
  const kit = brand && typeof brand.name === "string" ? brand : undefined;

  useEffect(() => {
    if (!dirty && !saving) return;
    const onClose = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true; };
    window.addEventListener("beforeunload", onClose);
    return () => window.removeEventListener("beforeunload", onClose);
  }, [dirty, saving]);

  function patchWords(words: Word[]) {
    setEdl(current => ({ ...current, words }));
  }
  function toggle(index: number, shift: boolean) {
    if (shift && selection.length) {
      const from = Math.min(selection[0], index);
      const to = Math.max(selection[0], index);
      setSelection(Array.from({ length: to - from + 1 }, (_, i) => from + i));
      return;
    }
    const words = edl.words.map((word, i) =>
      i === index ? { ...word, removed: !word.removed, reason: !word.removed ? "user" : null } : word);
    patchWords(words);
    setSelection([index]);
  }
  function restoreSelection() {
    if (!selection.length) return;
    patchWords(edl.words.map((word, i) => selection.includes(i) ? { ...word, removed: false, reason: null } : word));
  }

  async function save() {
    if (saving || !dirty) return saved;
    setSaving(true); setError("");
    try {
      const payload = await request(`/edits/${encodeURIComponent(saved.id)}`, {
        method: "PATCH",
        body: JSON.stringify({
          words: edl.words, output: edl.output, captions: edl.captions, intro: edl.intro,
          outro: edl.outro, punch_ins: (edl as FootageEdl & { punch_ins?: boolean }).punch_ins,
          overlays: edl.segments[0]?.overlays ?? [],
        }),
      }) as EditOut;
      if (payload.id !== saved.id || payload.version !== saved.version + 1) {
        throw new Error("The saved edit could not be confirmed.");
      }
      setSaved(payload); setEdl(payload.edl);
      void client.invalidateQueries({ queryKey: ["edits"] });
      return payload;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed. The working copy is intact.");
      throw err;
    } finally {
      setSaving(false);
    }
  }

  async function review() {
    try {
      const current = dirty ? await save() : saved;
      setSaved(current);
      setReviewing(true);
    } catch { /* inline error already set */ }
  }

  const removed = edl.words.filter(word => word.removed).length;
  const bar = <div className="revision-bar">
    <Link className="back-to-drafts" to={paths.library}>Library /</Link>
    <h1>Footage edit</h1>
    <span className={error ? "failure" : "meta"} role="status">{saving ? "Saving…" : error ? "Save failed" : dirty ? "Unsaved changes" : `Saved v${saved.version}`}</span>
    <button className="quiet" disabled={!dirty || saving} onClick={() => void save()}>Save</button>
    <button className="control primary" disabled={saving} onClick={() => void review()}>{dirty ? "Save and review" : `Review v${saved.version}`}</button>
  </div>;

  return <div className="editor-wrap">
    {header ? createPortal(bar, header) : bar}
    {error && <p role="alert" className="failure">{error} <button className="quiet" onClick={() => void save()}>Retry</button></p>}
    <div className="autoedit-frame">
      <section className="scene-tools">
        <h2>Transcript</h2>
        <p className="meta">{saved.stats.original_s.toFixed(1)}s original → {saved.stats.edited_s.toFixed(1)}s saved
          · {removed} words removed in this working copy</p>
        <p className="transcript">
          {edl.words.map((word, index) => {
            const gap = index > 0 ? word.start - edl.words[index - 1].end : 0;
            return <span key={`${word.start}-${index}`}>
              {gap >= 0.45 ? <span className="meta"> [{gap.toFixed(1)}s] </span> : null}
              <button type="button" className={`word${word.removed ? " removed" : ""}${selection.includes(index) ? " selected" : ""}`}
                onClick={event => toggle(index, event.shiftKey)}>{word.w}</button>
            </span>;
          })}
        </p>
        <div className="action-row">
          <button className="control" disabled={!selection.length} onClick={restoreSelection}>Restore cut</button>
          <button className="quiet" onClick={() => void request(`/media/${saved.media_id}/clips`, { method: "POST" })
            .then(payload => {
              const list = (payload as { clips?: Clip[] }).clips;
              if (!Array.isArray(list)) throw new Error("Clip suggestions were unavailable.");
              setClips(list);
            }).catch((err: unknown) => setError(err instanceof Error ? err.message : "Could not load highlight ranges."))}>
            Propose highlights
          </button>
        </div>
        {clips && clips.length === 0 && <p className="meta">No highlight ranges were returned.</p>}
        {clips?.map((clip, index) => <article key={`${clip.start}-${index}`} className="claim">
          <p>{clip.title}</p>
          <p className="meta">{clip.start.toFixed(1)}–{clip.end.toFixed(1)}s · {clip.hook}</p>
          <button className="quiet" onClick={() => {
            patchWords(edl.words.map(word => word.start >= clip.start && word.end <= clip.end
              ? { ...word, removed: false, reason: null }
              : { ...word, removed: true, reason: word.reason ?? "user" }));
          }}>Apply to working copy</button>
        </article>)}
      </section>
      <section className="stage">
        <p className="stage-heading">{String(edl.output).replace("x", ":")} preview</p>
        <div className="stage-fit">
          <Player component={Footage} inputProps={{
            src: saved.proxy_url, edl, crop: saved.crop_plan?.keys ?? [],
            brand: kit as never, words: wordsOut,
          }} durationInFrames={Math.max(frames, 1)} compositionWidth={size.width} compositionHeight={size.height}
            fps={30} style={{ width: "100%", maxHeight: "100%" }} controls />
        </div>
      </section>
      <aside className="inspector studio-stack">
        <h2>Crop and captions</h2>
        <label>Output<select value={edl.output} onChange={event => setEdl({ ...edl, output: event.target.value as FootageEdl["output"] })}>
          <option value="9x16">9:16</option><option value="16x9">16:9</option><option value="1x1">1:1</option>
        </select></label>
        {(["captions", "intro", "outro", "punch_ins"] as const).map(flag =>
          <label key={flag} className="action-row">
            <input type="checkbox" checked={Boolean((edl as FootageEdl & { punch_ins?: boolean })[flag])}
              onChange={event => setEdl({ ...edl, [flag]: event.target.checked } as FootageEdl)} />
            {flag.replace("_", " ")}
          </label>)}
        <h2>Overlays</h2>
        {(edl.segments[0]?.overlays ?? []).map((overlay, index) =>
          <div key={index} className="home-row">
            <span>{overlay.kind} {overlay.start.toFixed(1)}–{overlay.end.toFixed(1)}</span>
            <button className="quiet" onClick={() => {
              const overlays = (edl.segments[0]?.overlays ?? []).filter((_, i) => i !== index);
              const segments = edl.segments.map((segment, i) => i === 0 ? { ...segment, overlays } : segment);
              setEdl({ ...edl, segments });
            }}>Remove</button>
          </div>)}
        <button className="control" onClick={() => {
          const overlays = [...(edl.segments[0]?.overlays ?? []), {
            kind: "pattern" as const, start: 0, end: 3,
            scene: { id: "kp", type: "keypoint", narration: "Key point", term: "Note", definition: "Added overlay" },
          }];
          const segments = edl.segments.length ? edl.segments.map((segment, i) => i === 0 ? { ...segment, overlays } : segment)
            : [{ overlays }];
          setEdl({ ...edl, segments: segments as FootageEdl["segments"] });
        }}>Add overlay</button>
        <p className="meta">Crop keys come from the saved plan. Changing output updates the working copy until you save.</p>
      </aside>
      <section className="timeline">
        <h2>Cut list</h2>
        <p className="meta">Removed words stay recoverable until export. Applying a suggestion changes this working copy only.</p>
        <ol className="reading">{edl.words.filter(word => word.removed).map((word, index) =>
          <li key={`${word.start}-${index}`}>{word.w} · {word.reason ?? "cut"} · {word.start.toFixed(1)}s</li>)}</ol>
      </section>
    </div>
    {blocker.state === "blocked" && <Overlay kind="dialog" title="Leave editor?" onClose={blocker.reset}>
      <p>Leaving will discard unsaved changes.</p>
      <div className="action-row">
        <button className="control" onClick={blocker.reset}>Keep working</button>
        <button className="control primary" onClick={blocker.proceed}>Leave editor</button>
      </div>
    </Overlay>}
    {reviewing && <ReviewEdit edit={saved} onClose={() => setReviewing(false)} />}
  </div>;
}

function ReviewEdit({ edit, onClose }: { edit: EditOut; onClose: () => void }) {
  const client = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [queued, setQueued] = useState(false);
  const [error, setError] = useState("");
  const render = useQuery({
    ...studio.editRender(edit.id),
    enabled: queued || !!edit.export?.job_id,
    refetchInterval: query => {
      const status = query.state.data?.status ?? "";
      return ["queued", "running", "rendering"].includes(status) ? 2000 : false;
    },
  });
  const status = render.data;
  async function confirm() {
    setBusy(true); setError("");
    try {
      const fresh = await loadEdit(edit.id);
      if (fresh.version !== edit.version) throw new Error("This edit changed. Close and review the saved version.");
      const payload = await request(`/edits/${encodeURIComponent(edit.id)}/render?reviewed_version=${edit.version}`, { method: "POST" }) as {
        job_id?: string; status?: string; export?: EditRender;
      };
      if (!payload.job_id) throw new Error("Render did not return a job. Nothing was exported.");
      setQueued(true);
      await client.invalidateQueries({ queryKey: ["edit-render", edit.id] });
      await client.invalidateQueries({ queryKey: ["edit", edit.id] });
      await client.invalidateQueries({ queryKey: ["jobs"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Render was not started.");
    } finally {
      setBusy(false);
    }
  }
  const done = status?.status === "done" && !!status.output_url;
  const failed = status && ["failed", "error", "cancelled"].includes(status.status);
  return <Overlay kind="dialog" className="review-dialog" title={`Review edit · v${edit.version}`} onClose={() => !busy && onClose()}>
    <p>Original {edit.stats.original_s.toFixed(1)}s · Edited {edit.stats.edited_s.toFixed(1)}s</p>
    <p className="meta">Export creates a project-linked result only after the job succeeds. Nothing will be posted.</p>
    {status && <p role="status">Render {status.status}
      {status.progress != null ? ` · ${Math.round(status.progress * 100)}%` : ""}
      {status.reviewed_version != null ? ` · reviewed v${status.reviewed_version}` : ""}
      {status.project_id ? ` · project ${status.project_id}` : ""}</p>}
    {status?.error && <p role="alert" className="failure">{status.error}</p>}
    {failed && <p className="notice">The export did not finish. Original footage is unchanged.</p>}
    {done && <>
      <p className="verified">Validated export is ready.</p>
      {status.output_url && <video className="media-preview" src={status.output_url} controls />}
      {status.output_url && <a className="quiet" href={status.output_url}>Download export</a>}
      {status.asset_id && status.project_id &&
        <Link className="quiet" to={`/projects/${status.project_id}/assets/${status.asset_id}/edit`}>Open project result</Link>}
    </>}
    {error && <p role="alert" className="failure">{error}</p>}
    {render.error && <p role="alert" className="failure">{render.error.message}</p>}
    <div className="review-footer">
      {done || queued
        ? <button className="control" onClick={onClose}>Continue working</button>
        : <button className="control primary" disabled={busy} onClick={() => void confirm()}>Approve and render v{edit.version}</button>}
    </div>
  </Overlay>;
}
