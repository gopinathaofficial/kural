import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { request } from "../../api/http";
import { studio, type MediaItem } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { formatWhen } from "../../lib/format";
import { useFilters } from "../../lib/router";
import { paths, projectPath } from "../../nav";

async function uploadFile(file: File, onProgress: (pct: number) => void): Promise<MediaItem> {
  const start = await request("/media/uploads", {
    method: "POST",
    body: JSON.stringify({ filename: file.name, size: file.size, mime: file.type || "application/octet-stream" }),
  }) as { upload_id: string; chunk_size: number };
  if (!start?.upload_id || !start.chunk_size) throw new Error("The upload did not start.");
  const total = Math.ceil(file.size / start.chunk_size);
  for (let index = 0; index < total; index++) {
    const blob = file.slice(index * start.chunk_size, Math.min(file.size, (index + 1) * start.chunk_size));
    await request(`/media/uploads/${start.upload_id}/${index}`, { method: "PUT", body: blob });
    onProgress(Math.round(((index + 1) / total) * 100));
  }
  const done = await request(`/media/uploads/${start.upload_id}/complete`, { method: "POST" }) as MediaItem;
  if (!done?.id) throw new Error("The upload finished without a media record.");
  return done;
}

function durationLabel(seconds: number | null) {
  if (seconds == null || !Number.isFinite(seconds)) return "Duration unavailable";
  const whole = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}

function usageCount(item: MediaItem) {
  const usage = item.usage;
  if (usage) return (usage.projects?.length ?? 0) + (usage.edits?.length ?? 0) + (usage.assets?.length ?? 0);
  return item.project_ids?.length ?? 0;
}

function Preview({ item }: { item: MediaItem }) {
  const [failed, setFailed] = useState(false);
  if (item.kind === "image" && item.thumb_url && !failed) {
    return <img src={item.thumb_url} alt={item.filename} onError={() => setFailed(true)} />;
  }
  if (item.proxy_url && !failed) {
    return <video className="media-preview" src={item.proxy_url} controls onError={() => setFailed(true)} />;
  }
  if (item.thumb_url && !failed) {
    return <img src={item.thumb_url} alt="" onError={() => setFailed(true)} />;
  }
  return <p className="meta">No preview file is stored for this item yet.</p>;
}

export function MediaLibrary() {
  const { mediaId } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { params, change } = useFilters();
  const q = params.get("q") ?? "";
  const kind = params.get("kind") ?? "";
  const project = params.get("project") ?? "";
  const view = params.get("view") === "list" ? "list" : "grid";
  const media = useQuery(studio.media(q, kind));
  const detail = useQuery({ ...studio.mediaItem(mediaId ?? ""), enabled: !!mediaId });
  const projects = useQuery(studio.projects);
  const fileRef = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [attachTo, setAttachTo] = useState("");
  const [attaching, setAttaching] = useState(false);
  const [thumbFailed, setThumbFailed] = useState<Record<string, boolean>>({});
  const selected = mediaId ? detail.data : null;
  const rows = useMemo(() => {
    const list = media.data ?? [];
    if (!project) return list;
    return list.filter(item => (item.project_ids ?? []).includes(project)
      || item.usage?.projects?.some(row => row.id === project)
      || item.usage?.assets?.some(row => row.project_id === project));
  }, [media.data, project]);

  async function importFiles(files: FileList | null) {
    if (!files?.length) return;
    setError("");
    try {
      for (const file of Array.from(files)) {
        setProgress(0);
        const saved = await uploadFile(file, setProgress);
        await client.invalidateQueries({ queryKey: ["media"] });
        void navigate(`/media/${encodeURIComponent(saved.id)}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed. The file was not added.");
    } finally {
      setProgress(null);
    }
  }

  async function remove() {
    if (!selected) return;
    setError("");
    try {
      await request(`/media/${encodeURIComponent(selected.id)}`, { method: "DELETE" });
      setDeleting(false);
      await client.invalidateQueries({ queryKey: ["media"] });
      void navigate(paths.library);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed. The file is still in the library.");
    }
  }

  async function attach() {
    if (!selected || !attachTo) return;
    setAttaching(true); setError("");
    try {
      const saved = await studio.attachMedia(attachTo, selected.id);
      if (saved.status !== "attached" || saved.media_id !== selected.id || saved.project_id !== attachTo) {
        throw new Error("Attach was not confirmed. The file is still only in the library.");
      }
      await client.invalidateQueries({ queryKey: ["media"] });
      await client.invalidateQueries({ queryKey: ["media-item", selected.id] });
      await client.invalidateQueries({ queryKey: ["project-media", attachTo] });
      await client.invalidateQueries({ queryKey: ["project", attachTo] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not attach this file to the project.");
    } finally {
      setAttaching(false);
    }
  }

  async function detach(projectId: string) {
    if (!selected) return;
    setError("");
    try {
      const saved = await studio.detachMedia(projectId, selected.id);
      if (saved.status !== "detached") throw new Error("Detach was not confirmed.");
      await client.invalidateQueries({ queryKey: ["media"] });
      await client.invalidateQueries({ queryKey: ["media-item", selected.id] });
      await client.invalidateQueries({ queryKey: ["project-media", projectId] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not detach this file.");
    }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Library" action={
      <button className="control primary" onClick={() => fileRef.current?.click()}>Import media</button>
    } />
    <input ref={fileRef} className="sr-only" type="file" multiple accept="video/*,audio/*,image/*"
      onChange={event => void importFiles(event.target.files)} />
    <div className="list-filters">
      <label>Search<input type="search" defaultValue={q} placeholder="Filename, tags, transcript"
        onChange={event => change("q", event.target.value)} /></label>
      <label>Type<select value={kind} onChange={event => change("kind", event.target.value)}>
        <option value="">All types</option>
        <option value="video">Video</option>
        <option value="audio">Audio</option>
        <option value="image">Image</option>
      </select></label>
      <label>Used in project<select value={project} onChange={event => change("project", event.target.value)}>
        <option value="">Any project</option>
        {projects.data?.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
      </select></label>
      <div className="action-row">
        <button className="tool-tab" aria-pressed={view === "grid"} onClick={() => change("view", "grid")}>Grid</button>
        <button className="tool-tab" aria-pressed={view === "list"} onClick={() => change("view", "list")}>List</button>
      </div>
    </div>
    {progress !== null && <p role="status">Importing {progress}%</p>}
    {error && <p role="alert" className="failure">{error}</p>}
    <AsyncPanel query={media} name="library">
      {media.data?.length === 0 && <div className="notice">
        The library is empty. Import footage to start an edit. Original files stay local.
        <button className="quiet" onClick={() => fileRef.current?.click()}>Import media</button>
      </div>}
      {!!media.data?.length && rows.length === 0 && <div className="notice">
        No media matches these filters.
        <button className="quiet" onClick={() => { change("q", ""); change("kind", ""); change("project", ""); }}>Clear filters</button>
      </div>}
      <div className={selected ? "library-layout" : undefined}>
        <div className={view === "grid" ? "media-grid" : "studio-stack"}>
          {rows.map(item => view === "grid"
            ? <Link key={item.id} to={`/media/${item.id}`} className={`media-card${item.id === mediaId ? " selected" : ""}`}>
              {item.thumb_url && !thumbFailed[item.id]
                ? <img src={item.thumb_url} alt="" onError={() => setThumbFailed(current => ({ ...current, [item.id]: true }))} />
                : <span className="meta">No preview</span>}
              <strong>{item.filename}</strong>
              <span className="meta">{item.kind} · {durationLabel(item.duration_s)}</span>
            </Link>
            : <Link key={item.id} to={`/media/${item.id}`} className="home-row">
              <span className="row-title">{item.filename}</span>
              <span className="meta">{item.kind} · {durationLabel(item.duration_s)}</span>
            </Link>)}
        </div>
        {mediaId && <aside className="idea-panel studio-stack">
          <AsyncPanel query={detail} name="media">
            {selected && <>
              <div className="overlay-title"><h2>{selected.filename}</h2>
                <Link className="quiet" to={paths.library}>Close</Link></div>
              <Preview item={selected} />
              <p className="meta">
                {selected.probe?.width && selected.probe?.height ? `${selected.probe.width}×${selected.probe.height} · ` : ""}
                Local · {durationLabel(selected.duration_s)}
              </p>
              <p className="meta">Imported {formatWhen(selected.created_at)}</p>
              <p>{usageCount(selected) ? `Used by ${usageCount(selected)}` : "Not linked to a project yet."}</p>
              {(selected.usage?.projects ?? []).map(row =>
                <div key={row.id} className="action-row">
                  <Link className="quiet" to={projectPath(row.id)}>{row.title}</Link>
                  <button className="quiet" onClick={() => void detach(row.id)}>Detach</button>
                </div>)}
              {(selected.usage?.assets ?? []).map(asset =>
                <Link key={asset.id} className="quiet" to={projectPath(asset.project_id)}>{asset.title}</Link>)}
              {(selected.transcript?.segments ?? []).length > 0 &&
                <p className="reading">{selected.transcript!.segments!.map(segment => segment.text).join(" ")}</p>}
              <label>Use in project<select value={attachTo} onChange={event => setAttachTo(event.target.value)}>
                <option value="">Choose a project</option>
                {projects.data?.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
              </select></label>
              <div className="action-row">
                <button className="control" disabled={!attachTo || attaching} onClick={() => void attach()}>
                  {attaching ? "Attaching…" : "Use in project"}
                </button>
                {selected.kind === "video" || selected.kind === "audio"
                  ? <Link className="control primary" to={`/autoedit/${selected.id}`}>Start edit</Link>
                  : <p className="meta">Start edit is available for video and audio.</p>}
                <button className="control" onClick={() => setDeleting(true)}>Delete</button>
              </div>
            </>}
          </AsyncPanel>
        </aside>}
      </div>
    </AsyncPanel>
    {deleting && selected && <Overlay kind="dialog" title="Delete media?" onClose={() => setDeleting(false)}>
      <p>{selected.filename} will be removed from local storage.</p>
      <p>{usageCount(selected)
        ? `This file is referenced by ${usageCount(selected)} record${usageCount(selected) === 1 ? "" : "s"}.`
        : "No project usage was found for this file."}</p>
      {error && <p role="alert" className="failure">{error}</p>}
      <div className="action-row">
        <button className="control" onClick={() => setDeleting(false)}>Keep file</button>
        <button className="control primary" onClick={() => void remove()}>Delete media</button>
      </div>
    </Overlay>}
  </section>;
}
