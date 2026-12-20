import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { studio, type Asset, type Project } from "../../api/studio";
import { Cover } from "../../components/Cover";
import { ProjectsHeader } from "../../components/ProjectHeader";
import { AsyncPanel, Pagination, SearchField } from "../../components/Studio";
import { formatStatus } from "../../lib/format";
import { useFilters } from "../../lib/router";
import { dateLabel, kindLabel, needsReview, revision } from "../../lib/work";
import { draftPath, projectPath } from "../../nav";

const size = 25;
function kinds(row: Project) {
  return [...new Set([...Object.keys(row.asset_counts ?? {}), ...(row.brief?.formats ?? [])])];
}

export function Page() {
  const projects = useQuery(studio.projects);
  const assets = useQuery(studio.assets);
  const { params, page, change, clear } = useFilters();
  const q = params.get("q") ?? "";
  const status = params.get("status") ?? "";
  const format = params.get("format") ?? "";
  const sort = params.get("sort") ?? "newest";
  const all = projects.data ?? [];
  const grouped = new Map<string, Asset[]>();
  for (const asset of assets.data ?? []) {
    const rows = grouped.get(asset.project_id) ?? [];
    rows.push(asset);
    grouped.set(asset.project_id, rows);
  }
  const results = all.filter(row =>
    (!status || row.status === status) && (!format || kinds(row).includes(format)) &&
    [row.title, row.brief?.topic, row.brief?.source?.value].some(text => text?.toLowerCase().includes(q.trim().toLowerCase())),
  ).map(row => {
    const work = grouped.get(row.id) ?? [];
    const updated = work.reduce((date, asset) => {
      const time = revision(asset)?.created_at;
      return time && Date.parse(time) > Date.parse(date) ? time : date;
    }, row.updated_at ?? row.created_at ?? "");
    return { row, updated, work };
  }).sort((a, b) => sort === "title" ? a.row.title.localeCompare(b.row.title)
    : (Date.parse(b.updated ?? "") - Date.parse(a.updated ?? "")) * (sort === "oldest" ? -1 : 1));
  const rows = results.slice((page - 1) * size, page * size);
  return <section className="work-page studio-stack">
    <ProjectsHeader />
    <div className="list-filters">
      <SearchField value={q} label="Search title or topic…" change={change} />
      <label>Status<select value={status} onChange={e => change("status", e.target.value)}>
        <option value="">All statuses</option>
        {[...new Set(all.map(row => row.status))].map(value => <option key={value} value={value}>{formatStatus(value)}</option>)}
      </select></label>
      <label>Format<select value={format} onChange={e => change("format", e.target.value)}>
        <option value="">All formats</option>
        {[...new Set(all.flatMap(kinds))].map(kind => <option key={kind} value={kind}>{kindLabel(kind)}</option>)}
      </select></label>
      <label>Sort<select value={sort} onChange={e => change("sort", e.target.value)}>
        <option value="newest">Updated: newest first</option><option value="oldest">Updated: oldest first</option>
        <option value="title">Title: A to Z</option>
      </select></label>
    </div>
    {assets.error && <AsyncPanel query={assets} name="previews" />}
    <AsyncPanel query={projects} name="projects">
      {projects.data && (!rows.length ? <div className="notice">
        {params.size ? <>No matching projects. <button className="quiet" onClick={clear}>Clear filters</button></> : "No projects yet. Create a project to start a draft."}
      </div> : <div>
        <div className="work-row row-head"><span>Project</span><span>Work</span><span>Updated</span><span>Next</span></div>
        {rows.map(({ row, work, updated }) => {
          const failed = [row.status, row.run_status, ...work.map(item => item.status)].some(s => s === "failed" || s === "error");
          const review = !failed && work.some(needsReview);
          return <article key={row.id} className="work-row">
            <div className="row-lead"><Cover asset={work.find(item => item.thumb_url || item.files?.length) ?? work[0]} />
              <Link to={projectPath(row.id)} className="row-title">{row.title}</Link>
            </div>
            <div><p>{Object.keys(row.asset_counts ?? {}).map(kindLabel).join(" + ")}</p>
              <span className={failed ? "failure" : "meta"}>{failed ? "Needs attention" : formatStatus(row.status)}</span>
            </div>
            <time className="meta" dateTime={updated ?? undefined}>{dateLabel(updated)}</time>
            <Link className="quiet" to={review ? draftPath(row.id) : projectPath(row.id)}>{failed ? "Inspect" : review ? "Review" : "View"}</Link>
          </article>;
        })}
      </div>)}
      <Pagination total={results.length} page={page} size={size} change={change} />
    </AsyncPanel>
  </section>;
}
