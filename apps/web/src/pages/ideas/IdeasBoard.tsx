import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { studio, type Idea } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { useMedia } from "../../lib/router";
import { paths, projectPath } from "../../nav";

const STATUSES = [
  ["new", "Saved"], ["shortlisted", "Shortlisted"], ["researching", "In progress"],
  ["in_production", "In production"], ["published", "Published"],
] as const;

export function IdeasBoard() {
  const query = useQuery(studio.ideas);
  const client = useQueryClient();
  const [params, set] = useSearchParams();
  const small = useMedia("(max-width: 1199px)");
  const q = params.get("q") ?? "";
  const pillar = params.get("pillar") ?? "";
  const source = params.get("source") ?? "";
  const tab = params.get("tab") ?? "saved";
  const id = params.get("idea");
  const selected = query.data?.find(row => row.id === id);
  const ideas = (query.data ?? []).filter(row =>
    (!pillar || row.pillar === pillar) &&
    (!source || row.sources?.some(item => item.source_type === source)) &&
    (!q || row.title.toLowerCase().includes(q.toLowerCase()) || row.summary.toLowerCase().includes(q.toLowerCase())) &&
    (tab !== "saved" || ["new", "shortlisted"].includes(row.status)),
  );
  const mutation = useMutation({
    mutationFn: async (change: { id: string; status: string; position: number } | null) => {
      if (change) await studio.moveIdea(change.id, change.status, change.position);
      else await studio.scan();
    },
    onSuccess: () => client.invalidateQueries({ queryKey: studio.ideas.queryKey }),
  });
  const close = () => {
    const next = new URLSearchParams(params);
    next.delete("idea");
    set(next, { replace: true, preventScrollReset: true });
  };
  const trigger = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!id) trigger.current?.focus({ preventScroll: true });
  }, [id]);
  const panel = id && query.data && (selected
    ? <IdeaDetail key={id} idea={selected} move={status => mutation.mutate({ id, status, position: 0 })} />
    : <p role="alert">Idea not found.</p>);
  return <section className="work-page studio-stack">
    <PageHeader title="Ideas" action={<button className="control" disabled={mutation.isPending} onClick={() => mutation.mutate(null)}>Scan sources</button>} />
    <div className="section-links">
      {[["saved", "Saved"], ["discover", "Discover"], ["board", "Board"]].map(([key, label]) =>
        <button key={key} className="quiet" aria-current={tab === key ? "page" : undefined} onClick={() => {
          const next = new URLSearchParams(params); next.set("tab", key); set(next);
        }}>{label}</button>)}
    </div>
    <div className="list-filters">
      <label>Search<input type="search" value={q} onChange={e => {
        const next = new URLSearchParams(params); if (e.target.value) next.set("q", e.target.value); else next.delete("q"); set(next);
      }} /></label>
      <label>Topic<select value={pillar} onChange={e => {
        const next = new URLSearchParams(params); if (e.target.value) next.set("pillar", e.target.value); else next.delete("pillar"); set(next);
      }}>
        <option value="">All topics</option>
        {[...new Set(query.data?.map(row => row.pillar))].map(value => value && <option key={value}>{value}</option>)}
      </select></label>
      <label>Source<select value={source} onChange={e => {
        const next = new URLSearchParams(params); if (e.target.value) next.set("source", e.target.value); else next.delete("source"); set(next);
      }}>
        <option value="">All sources</option>
        {[...new Set(query.data?.flatMap(row => row.sources?.map(item => item.source_type) ?? []))].map(value =>
          <option key={value}>{value}</option>)}
      </select></label>
    </div>
    {mutation.error && <p role="alert" className="failure">{mutation.error.message}</p>}
    {tab === "discover" && <p className="notice">Discover shows the last scan result. Unavailable sources stay listed on each idea when the scan reports them.</p>}
    <AsyncPanel query={query} name="ideas">
      {query.data && <div className="ideas-layout">
        <div className="min-w-0">
          {!ideas.length ? <div className="notice">No matching ideas. <button className="quiet" onClick={() => set({})}>Clear filters</button></div>
            : ideas.map(row => {
              const next = new URLSearchParams(params); next.set("idea", row.id);
              return <article key={row.id} className="home-row">
                <Link preventScrollReset to={`?${next}`} className="row-title" aria-current={row.id === id ? "true" : undefined}
                  onClick={event => { trigger.current = event.currentTarget; }}>{row.title}</Link>
                <span className="meta">{[row.pillar, `${row.sources?.length ?? 0} sources`, STATUSES.find(([key]) => key === row.status)?.[1] ?? row.status].filter(Boolean).join(" · ")}</span>
              </article>;
            })}
        </div>
        {panel && (small ? <Overlay title="Idea" onClose={close}>{panel}</Overlay> :
          <aside aria-label="Idea" className="idea-panel">{panel}
            <button className="quiet" onClick={close}>Close</button>
          </aside>)}
      </div>}
    </AsyncPanel>
  </section>;
}

function IdeaDetail({ idea, move }: { idea: Idea; move: (status: string) => void }) {
  const navigate = useNavigate();
  const create = `${paths.create}?idea=${encodeURIComponent(idea.id)}`;
  const title = useRef<HTMLHeadingElement>(null);
  const projects = useQuery({ ...studio.projects, enabled: (idea.project_ids?.length ?? 0) > 1 });
  useEffect(() => title.current?.focus({ preventScroll: true }), []);
  return <div className="studio-stack">
    <h2 ref={title} tabIndex={-1}>{idea.title}</h2>
    <p className="reading">{idea.summary}</p>
    <h3>Sources</h3>
    {idea.sources?.map((source, i) => <p key={i}>
      {/^https?:\/\//i.test(source.url) ? <a href={source.url} className="quiet" target="_blank" rel="noreferrer">{source.title || source.url}</a> : source.title}
    </p>)}
    {!!Object.keys(idea.score ?? {}).length && <details><summary>Score factors</summary>
      {Object.entries(idea.score).map(([label, value]) => <p key={label}>{label}: {value}</p>)}
    </details>}
    <label>Move idea<select value={idea.status} onChange={e => move(e.target.value)}>
      {STATUSES.map(([status, label]) => <option key={status} value={status}>{label}</option>)}
    </select></label>
    {idea.project_ids?.length ? <>
      <p>Linked project{idea.project_ids.length > 1 ? "s" : ""}</p>
      {idea.project_ids.map(id => <Link key={id} className="quiet" to={projectPath(id)}>
        Open project{idea.project_ids.length > 1 && ` · ${projects.data?.find(row => row.id === id)?.title ?? id}`}
      </Link>)}
      <details><summary>More actions</summary>
        <button className="quiet" onClick={() => {
          if (window.confirm("Create another project for this idea?")) void navigate(`${create}&another=1`, { state: { confirmedIdea: idea.id } });
        }}>Create another</button>
      </details>
    </> : Array.isArray(idea.project_ids) ? <Link className="control primary" to={create}>Create project</Link>
      : <p role="alert">Project links unavailable. Refresh before creating a project.</p>}
  </div>;
}
