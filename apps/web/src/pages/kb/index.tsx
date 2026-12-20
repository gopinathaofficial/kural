import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { request } from "../../api/http";
import { studio, type KnowledgeDoc } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { formatWhen } from "../../lib/format";
import { useFilters } from "../../lib/router";
import { projectPath } from "../../nav";

type Hit = { id: string; text: string; title: string; score?: number | null };
type Persona = {
  tone: string; audience: string; do: string[]; dont: string[];
  banned_phrases: string[]; sample_posts: string[]; signature_cta: string;
};

function ingestionLabel(doc: KnowledgeDoc) {
  if (doc.ingestion_state === "ready" || doc.chunks > 0) return "Ingested";
  if (doc.ingestion_state === "incomplete" || doc.chunks === 0) return "Ingestion incomplete";
  return doc.ingestion_state || "Ingestion state unavailable";
}

export function Page() {
  const client = useQueryClient();
  const { params, change } = useFilters();
  const selectedId = params.get("doc") ?? "";
  const docs = useQuery(studio.knowledge);
  const detail = useQuery({ ...studio.knowledgeDoc(selectedId), enabled: !!selectedId });
  const personaQuery = useQuery(studio.persona);
  const projects = useQuery(studio.projects);
  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState("");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [error, setError] = useState("");
  const [personaDraft, setPersonaDraft] = useState<Persona | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [excludeProject, setExcludeProject] = useState("");
  const persona = personaDraft ?? (personaQuery.data as Persona | undefined) ?? null;
  const removingDoc = (detail.data?.id === removing ? detail.data : null) ?? docs.data?.find(doc => doc.id === removing);
  const selected = selectedId ? detail.data : null;

  async function reload() {
    await client.invalidateQueries({ queryKey: ["kb"] });
    await client.invalidateQueries({ queryKey: ["persona"] });
    setPersonaDraft(null);
  }

  async function run(action: () => Promise<unknown>) {
    setError("");
    try { await action(); await reload(); }
    catch (err) { setError(err instanceof Error ? err.message : "The knowledge request failed."); }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Knowledge" />
    {error && <p role="alert" className="failure">{error}</p>}
    <form className="studio-stack" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const form = event.currentTarget;
      void run(async () => {
        await request("/kb/documents", { method: "POST", body: new FormData(form) });
        form.reset();
      });
    }}>
      <label>Upload file<input name="file" type="file" /></label>
      <button className="control primary" type="submit">Upload</button>
    </form>
    <div className="list-filters">
      <label>URL<input value={url} onChange={event => setUrl(event.target.value)} placeholder="https://" /></label>
      <button className="control" disabled={!url.trim()} onClick={() => void run(async () => {
        await request("/kb/documents/json", { method: "POST", body: JSON.stringify({ url }) });
        setUrl("");
      })}>Add URL</button>
    </div>
    <div className="list-filters">
      <label>Repository<input value={repo} onChange={event => setRepo(event.target.value)} placeholder="owner/repo" /></label>
      <button className="control" disabled={!repo.trim()} onClick={() => void run(async () => {
        await request("/kb/documents/json", { method: "POST", body: JSON.stringify({ repo }) });
        setRepo("");
      })}>Add repo</button>
    </div>
    <div className={selectedId ? "library-layout" : undefined}>
      <AsyncPanel query={docs} name="knowledge">
        {docs.data?.length === 0 && <p className="notice">No knowledge documents yet. Upload a file, URL, or repository.</p>}
        {docs.data?.map(doc => <article key={doc.id} className="home-row">
          <div>
            <button className="row-title quiet" onClick={() => change("doc", doc.id)}>{doc.title}</button>
            <p className="meta">{doc.kind} · {doc.chunks} chunks · {doc.source || "Source unavailable"} · {formatWhen(doc.created_at)}</p>
            <p className="meta">{ingestionLabel(doc)}
              {doc.usage_count != null ? ` · Used by ${doc.usage_count}` : ""}
              {doc.exclusions?.excluded ? " · Excluded" : ""}</p>
          </div>
          <button className="quiet" onClick={() => { change("doc", doc.id); setRemoving(doc.id); }}>Delete</button>
        </article>)}
      </AsyncPanel>
      {selectedId && <aside className="idea-panel studio-stack">
        <AsyncPanel query={detail} name="document">
          {selected && <>
            <div className="overlay-title"><h2>{selected.title}</h2>
              <button className="quiet" onClick={() => change("doc", "")}>Close</button></div>
            <p className="meta">{selected.kind} · {ingestionLabel(selected)} · {selected.chunks} chunks</p>
            <p className="meta">Provenance: {selected.provenance?.source || selected.source || "Source unavailable"}</p>
            <h3>Project use</h3>
            {(selected.usage ?? []).length === 0 && <p className="meta">No project currently references this document.</p>}
            {selected.usage?.map(row => <Link key={row.id} className="quiet" to={projectPath(row.id)}>
              {row.title}{row.via ? ` · ${row.via}` : ""}
            </Link>)}
            <h3>Exclusions</h3>
            <p className="meta">{selected.exclusions?.excluded ? "Excluded from all projects." : "Not globally excluded."}</p>
            {(selected.exclusions?.excluded_project_ids ?? []).map(id => {
              const project = projects.data?.find(row => row.id === id);
              return <div key={id} className="action-row">
                <span>{project?.title ?? id}</span>
                <button className="quiet" onClick={() => void run(() => studio.excludeKnowledge(selected.id, false, id))}>Include again</button>
              </div>;
            })}
            <label>Exclude from project<select value={excludeProject} onChange={event => setExcludeProject(event.target.value)}>
              <option value="">Choose a project</option>
              {projects.data?.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
            </select></label>
            <div className="action-row">
              <button className="control" disabled={!excludeProject} onClick={() => void run(() => studio.excludeKnowledge(selected.id, true, excludeProject))}>
                Exclude from next use
              </button>
              <button className="control" onClick={() => void run(() => studio.excludeKnowledge(selected.id, !selected.exclusions?.excluded))}>
                {selected.exclusions?.excluded ? "Clear global exclusion" : "Exclude globally"}
              </button>
            </div>
            <button className="quiet" onClick={() => setRemoving(selected.id)}>Delete</button>
          </>}
        </AsyncPanel>
      </aside>}
    </div>
    <div className="list-filters">
      <label>Search<input value={query} onChange={event => setQuery(event.target.value)} /></label>
      <button className="control" disabled={!query.trim()} onClick={() => void request(`/kb/search?q=${encodeURIComponent(query)}`)
        .then(rows => {
          if (!Array.isArray(rows)) throw new Error("Search did not return a list.");
          setHits(rows as Hit[]);
        }).catch((err: unknown) => setError(err instanceof Error ? err.message : "Search failed."))}>Search</button>
    </div>
    {hits && hits.length === 0 && <p className="meta">No matching passages.</p>}
    {hits?.map(hit => <article key={hit.id} className="claim">
      <p className="meta">{hit.title}{hit.score == null ? "" : ` · ${hit.score}`}</p>
      <p className="reading">{hit.text}</p>
    </article>)}
    <section className="studio-stack">
      <h2>Persona</h2>
      <AsyncPanel query={personaQuery} name="persona">
        {persona && <>
          <label>Tone<textarea value={persona.tone} onChange={event => setPersonaDraft({ ...persona, tone: event.target.value })} /></label>
          <label>Audience<input value={persona.audience} onChange={event => setPersonaDraft({ ...persona, audience: event.target.value })} /></label>
          <label>Do<textarea value={persona.do.join("\n")} onChange={event => setPersonaDraft({ ...persona, do: event.target.value.split("\n") })} /></label>
          <label>Don't<textarea value={persona.dont.join("\n")} onChange={event => setPersonaDraft({ ...persona, dont: event.target.value.split("\n") })} /></label>
          <label>Banned phrases<textarea value={persona.banned_phrases.join("\n")} onChange={event => setPersonaDraft({ ...persona, banned_phrases: event.target.value.split("\n") })} /></label>
          <button className="control primary" onClick={() => void run(() => request("/persona", { method: "PUT", body: JSON.stringify(persona) }))}>Save persona</button>
        </>}
      </AsyncPanel>
    </section>
    {removingDoc && <Overlay kind="dialog" title="Delete document?" onClose={() => setRemoving(null)}>
      <p>{removingDoc.title}</p>
      {(removingDoc.usage ?? []).length > 0
        ? <>
          <p>This document is used by:</p>
          {removingDoc.usage!.map(row => <p key={row.id} className="meta">{row.title}</p>)}
        </>
        : <p>No project usage was reported. Deleting removes local chunks only.</p>}
      <div className="action-row">
        <button className="control" onClick={() => setRemoving(null)}>Keep document</button>
        <button className="control primary" onClick={() => void run(async () => {
          await request(`/kb/documents/${removingDoc.id}`, { method: "DELETE" });
          setRemoving(null);
          if (selectedId === removingDoc.id) change("doc", "");
        })}>Delete document</button>
      </div>
    </Overlay>}
  </section>;
}
