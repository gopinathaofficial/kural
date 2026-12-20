import { Link, NavLink, useNavigate } from "react-router";
import type { Project } from "../api/studio";
import { formatStatus } from "../lib/format";
import { useMedia } from "../lib/router";
import { draftPath, paths, projectPath, reportPath } from "../nav";
import { Icon } from "./Icon";
import { PageHeader } from "./Studio";

export function ProjectsHeader() {
  return <>
    <PageHeader title="Projects" action={<Link className="control primary" to={paths.create}><Icon name="plus" />New project</Link>} />
    <div className="section-links">
      <NavLink end to={paths.projects}>All projects</NavLink>
      <NavLink to={paths.research}>Research history</NavLink>
    </div>
  </>;
}

export function ProjectHeader({ project, section, runId, status, audience }: {
  project: Project; section: string; runId?: string; status?: string; audience?: string | null;
}) {
  const navigate = useNavigate();
  const mobile = useMedia("(max-width: 767px)");
  const base = projectPath(project.id);
  const drafts = draftPath(project.id);
  const research = runId ? reportPath(runId, project.id) : `${base}/research`;
  const count = project.asset_count;
  const sections = [
    ["overview", "Overview", base], ["research", "Research", research],
    ["drafts", `Drafts ${count}`, drafts], ["publishing", "Publishing", `${base}/publishing`],
    ["results", "Results", `${base}/results`],
  ];
  const meta = [project.pillar, audience ?? project.brief?.audience].filter(Boolean).map(value => formatStatus(value!));
  return <>
    <Link to={paths.projects} className="quiet self-start"><Icon name="back" />Projects</Link>
    <PageHeader title={project.title} meta={<>
      {meta.length ? `${meta.join(" · ")} · ` : ""}
      <span role="status">{status ? `Research ${status === "done" ? "complete" : formatStatus(status)}` : formatStatus(project.status)}</span>
    </>} action={section !== "drafts" && count > 0 ?
      <Link className="control primary" to={drafts}>View {count} draft{count !== 1 ? "s" : ""}</Link> : null} />
    {mobile ? <label>Project section<select value={section} onChange={e => {
      const match = sections.find(([key]) => key === e.target.value);
      if (match) void navigate(match[2]);
    }}>{sections.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      : <div role="group" className="section-links" aria-label="Project sections">
        {sections.map(([key, label, url]) => <Link key={key} to={url} aria-current={key === section ? "page" : undefined}>{label}</Link>)}
      </div>}
  </>;
}
