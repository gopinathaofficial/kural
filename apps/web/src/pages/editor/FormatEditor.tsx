import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useBlocker, useOutletContext } from "react-router";
import { isRecord } from "../../api/normalize";
import { studio, type Asset } from "../../api/studio";
import { ApiError } from "../../api/types";
import { Overlay } from "../../components/Studio";
import { kindLabel } from "../../lib/work";
import { draftPath } from "../../nav";

type Slide = {
  kind: string; title: string; body?: string | null; bullets?: string[];
  code?: { lang?: string; lines?: string[] } | null;
  diagram?: { mermaid?: string | null } | null;
  alt?: string;
};
type Chapter = { t: string; title: string };
type YtSection = { title: string; narration: string; visual?: string };
type Thumb = { hook_text: string; layout: string };

const TEXT_KINDS = new Set(["thread", "linkedin", "blog", "yt_long"]);
const SLIDE_KINDS = new Set(["carousel", "linkedin_doc", "image_post", "thumbnail"]);

function slidesOf(doc: Record<string, unknown>): Slide[] {
  if (Array.isArray(doc.slides)) return doc.slides.filter(isRecord) as Slide[];
  if (isRecord(doc.slide)) return [doc.slide as Slide];
  return [];
}

export function FormatEditor({ asset }: { asset: Asset }) {
  const client = useQueryClient();
  const { header } = useOutletContext<{ header: HTMLDivElement | null }>();
  const [saved, setSaved] = useState(asset);
  const [doc, setDoc] = useState<Record<string, unknown>>(asset.doc ?? {});
  const [index, setIndex] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [conflict, setConflict] = useState<Asset | null>(null);
  const [exported, setExported] = useState<{ url?: string; path?: string; kind?: string }[]>([]);
  const dirty = JSON.stringify(doc) !== JSON.stringify(saved.doc);
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    (dirty || saving) && currentLocation.pathname !== nextLocation.pathname);
  const slides = slidesOf(doc);
  const versions = saved.versions ?? [];
  const issues = versions.find(row => row.version === saved.current_version)?.validation?.violations ?? [];

  useEffect(() => {
    if (!dirty && !saving) return;
    const onClose = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true; };
    window.addEventListener("beforeunload", onClose);
    return () => window.removeEventListener("beforeunload", onClose);
  }, [dirty, saving]);

  async function current() {
    return client.fetchQuery({ ...studio.asset(saved.id), staleTime: 0 });
  }

  async function save(review = false) {
    if (saving || (!dirty && !review)) return;
    setSaving(true);
    setError("");
    try {
      const fresh = await current();
      if (fresh.current_version !== saved.current_version) {
        setConflict(fresh);
        setError("This draft changed in another session.");
        return;
      }
      if (dirty) {
        const row = await studio.saveVersion(saved.id, doc, saved.current_version);
        const updated = { ...fresh, doc: row.doc, current_version: row.version, status: "draft",
          versions: [...(fresh.versions ?? []), row] };
        setSaved(updated);
        setDoc(row.doc);
        client.setQueryData(studio.asset(saved.id).queryKey, updated);
        for (const key of [["assets"], ["projects"], ["project", saved.project_id]]) void client.invalidateQueries({ queryKey: key });
      }
      setReviewing(review);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
      if (err instanceof ApiError && err.status === 409) {
        try { setConflict(await current()); } catch { /* Keep the working copy. */ }
      }
    } finally {
      setSaving(false);
    }
  }

  async function exportText() {
    setSaving(true);
    setError("");
    try {
      const fresh = await current();
      if (fresh.current_version !== saved.current_version) {
        setConflict(fresh);
        setError("This draft changed in another session.");
        return;
      }
      const result = await studio.assetAction(saved.id, "export", { expected_version: saved.current_version });
      if (!result.files?.length) throw new Error("Export produced no files.");
      setExported(result.files);
      const updated = await current();
      setSaved(updated);
      client.setQueryData(studio.asset(saved.id).queryKey, updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setSaving(false);
    }
  }

  const title = saved.title || kindLabel(saved.kind);
  const status = saving ? "Saving…" : error ? "Save failed" : dirty ? "Unsaved changes" : `Saved v${saved.current_version}`;
  const bar = <div className="revision-bar">
    <Link className="back-to-drafts" to={`${draftPath(saved.project_id)}#asset-${saved.id}`}>Drafts /</Link>
    <h1 title={title}>{title} / {kindLabel(saved.kind)}</h1>
    <span className={error ? "failure" : "meta"} role="status">{status}</span>
    <button className="quiet" disabled={!dirty || saving} onClick={() => void save()}>Save</button>
    {TEXT_KINDS.has(saved.kind) && saved.approved && !dirty &&
      <button className="quiet" disabled={saving} onClick={() => void exportText()}>Export text</button>}
    <button className="control primary" disabled={saving} onClick={() => void save(true)}>
      {dirty ? "Save and review" : `Review v${saved.current_version}`}
    </button>
  </div>;

  return <div className="editor-wrap">
    {header && createPortal(bar, header)}
    {error && <div className="notice" role="alert">{error}
      <button className="quiet" onClick={() => void save()}>Retry</button>
    </div>}
    {exported.length > 0 && <p className="notice" role="status">Exported {exported.length} file{exported.length === 1 ? "" : "s"}.
      {exported.map(file => file.url ? <a key={file.path || file.url} className="quiet" href={file.url}> {file.path || file.kind}</a> : null)}
    </p>}
    {(saved.files ?? []).length > 0 && exported.length === 0 && <p className="meta">
      {(saved.files ?? []).map(file => file.url ? <a key={file.path || file.url} className="quiet" href={file.url}>Download {file.kind || "file"} </a> : null)}
    </p>}
    <div className={`format-frame${TEXT_KINDS.has(saved.kind) ? " writing" : ""}`}>
      {!TEXT_KINDS.has(saved.kind) && saved.kind !== "thumbnail" && <aside className="scene-tools studio-stack">
        <h2>{saved.kind === "image_post" ? "Slide" : "Slides"} {slides.length || ""}</h2>
        {slides.map((slide, i) => <button key={`${slide.title}-${i}`} className="scene-row" aria-pressed={index === i}
          onClick={() => setIndex(i)}>
          <span className="meta">{String(i + 1).padStart(2, "0")}</span>
          <span>{slide.title || `Slide ${i + 1}`}</span>
        </button>)}
        {saved.kind !== "image_post" && <div className="action-row">
          <button className="quiet" onClick={() => setDoc({ ...doc, slides: [...slides, { kind: "concept", title: "New slide", alt: "" }] })}>Add slide</button>
          <button className="quiet" disabled={!slides[index]} onClick={() => {
            const copy = { ...slides[index], title: `${slides[index].title} copy` };
            const next = [...slides]; next.splice(index + 1, 0, copy); setDoc({ ...doc, slides: next });
          }}>Duplicate slide</button>
        </div>}
      </aside>}
      <section className="stage" aria-label={`${kindLabel(saved.kind)} preview`}>
        <FormatPreview asset={saved} doc={doc} index={index} />
      </section>
      <aside className="inspector studio-stack">
        <FormatInspector kind={saved.kind} doc={doc} index={index} change={setDoc} />
      </aside>
    </div>
    {blocker.state === "blocked" && <Overlay kind="dialog" title="Leave editor?" onClose={blocker.reset}>
      <p>{saving ? "A revision is being saved. Wait for it to finish." : "Leaving will discard unsaved changes."}</p>
      <div className="action-row">
        <button className="control" onClick={blocker.reset}>Keep working</button>
        <button className="control primary" disabled={saving} onClick={blocker.proceed}>Leave editor</button>
      </div>
    </Overlay>}
    {conflict && <Overlay kind="dialog" title="Revision conflict" onClose={() => setConflict(null)}>
      <p>Editing v{saved.current_version} · Server v{conflict.current_version}. Your working copy is intact.</p>
      <div className="action-row">
        <button className="control" onClick={() => {
          if (window.confirm("Discard local edits and reload the server version?")) {
            setSaved(conflict); setDoc(conflict.doc); setConflict(null); setError("");
          }
        }}>Reload</button>
        <button className="control primary" onClick={() => setConflict(null)}>Keep working copy</button>
      </div>
    </Overlay>}
    {reviewing && <FormatReview asset={saved} doc={doc} issues={issues} onClose={() => setReviewing(false)} />}
  </div>;
}

function FormatPreview({ asset, doc, index }: { asset: Asset; doc: Record<string, unknown>; index: number }) {
  if (asset.kind === "blog") {
    return <article className="reading-column">
      <h2>{String(doc.title ?? asset.title)}</h2>
      <p className="reading">{String(doc.markdown ?? "")}</p>
    </article>;
  }
  if (asset.kind === "linkedin") {
    return <article className="reading-column">
      <p className="meta">{String(doc.hook_line ?? "")}</p>
      <p className="reading">{String(doc.text ?? "")}</p>
    </article>;
  }
  if (asset.kind === "thread") {
    const posts = Array.isArray(doc.posts) ? doc.posts.filter(isRecord) : [];
    return <ol className="reading-column">{posts.map((post, i) =>
      <li key={i}><p className="meta">Post {i + 1}</p><p className="reading">{String(post.text ?? "")}</p></li>)}</ol>;
  }
  if (asset.kind === "yt_long") {
    const script = Array.isArray(doc.script) ? doc.script.filter(isRecord) : [];
    return <article className="reading-column">
      <h2>{String(doc.title ?? asset.title)}</h2>
      <p className="notice">Script only. No long-form video exists for this draft.</p>
      {script.map((section, i) => <section key={i}><h3>{String(section.title ?? `Section ${i + 1}`)}</h3>
        <p className="reading">{String(section.narration ?? "")}</p></section>)}
    </article>;
  }
  if (asset.kind === "thumbnail") {
    const variants = Array.isArray(doc.variants) ? doc.variants.filter(isRecord) as Thumb[] : [];
    return <div className="thumb-grid">{variants.map((variant, i) =>
      <article key={i} className="notice"><p>{variant.hook_text}</p><p className="meta">{variant.layout}{doc.picked === i ? " · Picked" : ""}</p></article>)}</div>;
  }
  const slides = slidesOf(doc);
  const slide = slides[Math.min(index, Math.max(slides.length - 1, 0))];
  if (!slide) return <p className="notice">No slides are saved on this draft.</p>;
  return <article className="slide-preview">
    <p className="meta">{index + 1} of {slides.length}</p>
    <h2>{slide.title}</h2>
    {slide.body && <p className="reading">{slide.body}</p>}
    {!!slide.bullets?.length && <ul>{slide.bullets.map(item => <li key={item}>{item}</li>)}</ul>}
    {!slide.alt && <p className="warning">Missing alt text</p>}
  </article>;
}

function FormatInspector({ kind, doc, index, change }: {
  kind: string; doc: Record<string, unknown>; index: number; change: (doc: Record<string, unknown>) => void;
}) {
  if (kind === "blog") return <>
    <h2>Blog</h2>
    <label>Title<input value={String(doc.title ?? "")} onChange={e => change({ ...doc, title: e.target.value })} /></label>
    <label>Slug<input value={String(doc.slug ?? "")} onChange={e => change({ ...doc, slug: e.target.value })} /></label>
    <label>Meta description<textarea value={String(doc.meta_description ?? "")} onChange={e => change({ ...doc, meta_description: e.target.value })} /></label>
    <label>Markdown<textarea rows={16} value={String(doc.markdown ?? "")} onChange={e => change({ ...doc, markdown: e.target.value })} /></label>
  </>;
  if (kind === "linkedin") return <>
    <h2>LinkedIn</h2>
    <label>Hook<input value={String(doc.hook_line ?? "")} onChange={e => change({ ...doc, hook_line: e.target.value })} /></label>
    <label>Body<textarea rows={12} value={String(doc.text ?? "")} onChange={e => change({ ...doc, text: e.target.value })} /></label>
    <p className="meta">{String(doc.text ?? "").length} / 3000</p>
  </>;
  if (kind === "thread") {
    const posts = Array.isArray(doc.posts) ? [...doc.posts] : [];
    return <>
      <h2>Thread</h2>
      {posts.map((post, i) => {
        const row = isRecord(post) ? post : { text: "" };
        return <label key={i}>Post {i + 1}<textarea rows={4} value={String(row.text ?? "")} onChange={e => {
          const next = posts.map((item, n) => n === i ? { ...(isRecord(item) ? item : {}), text: e.target.value } : item);
          change({ ...doc, posts: next });
        }} /></label>;
      })}
      <button className="quiet" disabled={posts.length >= 12} onClick={() => change({ ...doc, posts: [...posts, { text: "", media: "none" }] })}>Add post</button>
    </>;
  }
  if (kind === "yt_long") {
    const script = Array.isArray(doc.script) ? [...doc.script] : [];
    const chapters = Array.isArray(doc.chapters) ? doc.chapters.filter(isRecord) as Chapter[] : [];
    return <>
      <h2>YouTube script</h2>
      <label>Title<input value={String(doc.title ?? "")} onChange={e => change({ ...doc, title: e.target.value })} /></label>
      <label>Description<textarea value={String(doc.description ?? "")} onChange={e => change({ ...doc, description: e.target.value })} /></label>
      {chapters.map((chapter, i) => <p key={i} className="meta">{chapter.t} · {chapter.title}</p>)}
      {script.map((section, i) => {
        const row = isRecord(section) ? section as YtSection : { title: "", narration: "" };
        return <label key={i}>Section {i + 1}<input value={row.title} onChange={e => {
          const next = script.map((item, n) => n === i ? { ...(isRecord(item) ? item : {}), title: e.target.value } : item);
          change({ ...doc, script: next });
        }} /><textarea rows={4} value={row.narration} onChange={e => {
          const next = script.map((item, n) => n === i ? { ...(isRecord(item) ? item : {}), narration: e.target.value } : item);
          change({ ...doc, script: next });
        }} /></label>;
      })}
    </>;
  }
  if (kind === "thumbnail") {
    const variants = Array.isArray(doc.variants) ? doc.variants.filter(isRecord) as Thumb[] : [];
    return <>
      <h2>Thumbnail</h2>
      {variants.map((variant, i) => <label key={i}>Variant {i + 1}
        <input value={variant.hook_text} onChange={e => {
          const next = variants.map((item, n) => n === i ? { ...item, hook_text: e.target.value } : item);
          change({ ...doc, variants: next });
        }} />
      </label>)}
    </>;
  }
  const slides = slidesOf(doc);
  const slide = slides[index];
  if (!slide) return <p className="meta">Select a slide to edit.</p>;
  const update = (patch: Partial<Slide>) => {
    const next = slides.map((item, i) => i === index ? { ...item, ...patch } : item);
    change(kind === "image_post" ? { ...doc, slide: next[0] } : { ...doc, slides: next });
  };
  return <>
    <h2>Slide {index + 1}</h2>
    <label>Title<input value={slide.title} onChange={e => update({ title: e.target.value })} /></label>
    <label>Body<textarea value={slide.body ?? ""} onChange={e => update({ body: e.target.value })} /></label>
    <label>Alt text<textarea value={slide.alt ?? ""} onChange={e => update({ alt: e.target.value })} /></label>
    {kind !== "image_post" && <label>Caption<textarea value={String(doc.caption ?? "")} onChange={e => change({ ...doc, caption: e.target.value })} /></label>}
    {kind === "image_post" && <label>Caption<textarea value={String(doc.caption ?? "")} onChange={e => change({ ...doc, caption: e.target.value })} /></label>}
  </>;
}

function FormatReview({ asset, doc, issues, onClose }: {
  asset: Asset; doc: Record<string, unknown>; issues: { message?: string | null }[]; onClose: () => void;
}) {
  const client = useQueryClient();
  const query = useQuery({ ...studio.asset(asset.id), staleTime: 0 });
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState("");
  const [error, setError] = useState("");
  const text = TEXT_KINDS.has(asset.kind);
  const stale = query.data && query.data.current_version !== asset.current_version;
  async function confirm() {
    setBusy(true); setError("");
    try {
      const fresh = await client.fetchQuery({ ...studio.asset(asset.id), staleTime: 0 });
      if (fresh.current_version !== asset.current_version) throw new Error("The saved version changed. Close and compare before reviewing again.");
      const approved = await studio.assetAction(asset.id, "approve", { expected_version: asset.current_version });
      if (approved.current_version !== asset.current_version) throw new Error("This approval could not be verified.");
      if (!text && SLIDE_KINDS.has(asset.kind)) {
        const rendered = await studio.assetAction(asset.id, "render", { expected_version: asset.current_version });
        setResult(rendered.job_id ? `Approved and queued render ${rendered.job_id}. Nothing was posted.` : "Approved. Render did not return a job.");
      } else {
        const exported = await studio.assetAction(asset.id, "export", { expected_version: asset.current_version });
        if (!exported.files?.length) throw new Error("Text export produced no files.");
        setResult(`Approved and exported ${kindLabel(asset.kind)} v${asset.current_version}. ${exported.files.length} file(s). Nothing was posted.`);
      }
      for (const key of ["asset", "assets", "project", "jobs"]) void client.invalidateQueries({ queryKey: [key] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed.");
    } finally {
      setBusy(false);
    }
  }
  return <Overlay kind="dialog" className="review-dialog" title={`Review ${kindLabel(asset.kind)} · v${asset.current_version}`} onClose={() => !busy && onClose()}>
    <FormatPreview asset={asset} doc={doc} index={0} />
    {issues.map((issue, i) => <p key={i} className="warning">{issue.message || JSON.stringify(issue)}</p>)}
    {stale && <p role="alert" className="failure">This revision changed in another tab. Close and reload before approving.</p>}
    <p className="meta">Nothing will be posted.</p>
    {error && <p role="alert" className="failure">{error}</p>}
    <div className="review-footer">
      {result ? <p role="status">{result}</p> : issues.length || stale ?
        <button className="control primary" onClick={onClose}>Fix issues</button> :
        <button className="control primary" disabled={busy} onClick={() => void confirm()}>
          {text ? `Approve and export v${asset.current_version}` : `Approve and render v${asset.current_version}`}
        </button>}
    </div>
  </Overlay>;
}
