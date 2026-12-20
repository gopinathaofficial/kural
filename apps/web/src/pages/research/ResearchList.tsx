import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { studio } from "../../api/studio";
import { ProjectsHeader } from "../../components/ProjectHeader";
import { AsyncPanel, Pagination, SearchField } from "../../components/Studio";
import { formatStatus } from "../../lib/format";
import { useFilters } from "../../lib/router";
import { dateLabel } from "../../lib/work";
import { reportPath } from "../../nav";

const sources = ["web", "reddit", "github", "hn", "youtube", "stackoverflow", "devto", "arxiv", "hf_papers", "lobsters", "rss", "x", "linkedin"];

export function ResearchList() {
  const { params, page, change, clear } = useFilters();
  const q = params.get("q") ?? "";
  const source = params.get("source") ?? "";
  const sort = params.get("sort") === "oldest" ? "oldest" : "newest";
  const history = useQuery(studio.history({ q, source, page, sort }));
  const data = history.data;
  return <section className="work-page studio-stack">
    <ProjectsHeader />
    <div className="list-filters">
      <SearchField value={q} label="Search research topics…" change={change} />
      <label>Source<select value={source} onChange={e => change("source", e.target.value)}>
        <option value="">All sources</option>
        {sources.map(kind => <option key={kind} value={kind}>{kind === "github" ? "GitHub" : kind}</option>)}
      </select></label>
      <label>Run date<select value={sort} onChange={e => change("sort", e.target.value)}>
        <option value="newest">Newest first</option><option value="oldest">Oldest first</option>
      </select></label>

    </div>
    <AsyncPanel name="research history" query={history}>
      {data && (!data.items.length ? <div className="notice">
        {params.size ? <>No matching runs. <button className="quiet" onClick={clear}>Clear filters</button></> : "No research yet. Start a project to see its report here."}
      </div> : <div>
        <div className="work-row row-head"><span>Topic and project</span><span>Sources and status</span><span>Run date</span><span>Report</span></div>
        {data.items.map(run => {
          const to = reportPath(run.id, run.project_id);
          return <article key={run.id} className="work-row">
            <div>
              <Link className="row-title" to={to}>{run.topic}</Link>
              <p className="meta">{run.project_id ? <>Project <code>{run.project_id}</code></> : "Standalone"} · <code>{run.id}</code></p>
            </div>
            <div><p>{run.source_types.join(" · ") || "No sources"}</p>
              <span className={["failed", "error"].includes(run.status) ? "failure" : "meta"}>{formatStatus(run.status)}</span>
            </div>
            <time className="meta" dateTime={run.created_at ?? undefined}>{dateLabel(run.created_at)}</time>
            <Link className="quiet" to={to}>Open report</Link>
          </article>;
        })}
      </div>)}
      {data && <Pagination total={data.total} page={data.page} size={data.page_size} change={change} />}
    </AsyncPanel>
  </section>;
}
