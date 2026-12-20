import { useQuery } from "@tanstack/react-query";
import { Link, useOutletContext } from "react-router";
import { studio } from "../api/studio";
import { Cover } from "../components/Cover";
import { Icon } from "../components/Icon";
import { AsyncPanel, PageHeader } from "../components/Studio";
import { formatStatus } from "../lib/format";
import { dateLabel, kindLabel, lastSceneLabel, needsReview, revision, upcomingLabel } from "../lib/work";
import { assetPath, draftPath, paths, projectPath, reportPath } from "../nav";

export function Dashboard() {
  const { activity } = useOutletContext<{ activity: () => void }>();
  const projects = useQuery(studio.projects);
  const assets = useQuery(studio.assets);
  const jobs = useQuery(studio.jobs);
  const calendar = useQuery(studio.upcoming);
  const runs = useQuery(studio.history());
  const settings = useQuery(studio.settings);
  const empty = projects.data?.length === 0 && runs.data?.total === 0 && assets.data?.length === 0;
  const recent = assets.data?.flatMap(asset => {
    const version = revision(asset);
    return version?.created_at ? [{ asset, version }] : [];
  }).sort((a, b) => Date.parse(b.version.created_at ?? "") - Date.parse(a.version.created_at ?? ""));
  const resume = recent?.[0];
  const review = assets.data?.filter(needsReview).slice(0, 4);
  const projectTitle = (id: string) => projects.data?.find(p => p.id === id)?.title;
  const upcoming = calendar.data?.[0];
  const jobsList = jobs.data?.slice(0, 3);
  return <section className="work-page studio-stack home-page">
    <PageHeader title="Home" action={!empty && <Link className="control primary" to={paths.create}><Icon name="plus" />New project</Link>} />
    <AsyncPanel query={projects} name="projects" />
    {empty && <section className="studio-stack introduction">
      <h2>Start a project in Kural Studio</h2>
      <p className="reading">Bring a topic or your own footage. Review the research, then edit your drafts.</p>
      <div className="action-row">
        <Link to={paths.create} className="control primary">Create your first project</Link>
        <Link to={paths.library} className="control">Import footage</Link>
      </div>
      {settings.data && (["deepseek", "searxng", "renderer"] as const).map(key =>
        settings.data[key] === false && <Link key={key} className="quiet" to={paths.settings}>Check {key} setup</Link>)}
    </section>}
    <div className="home-grid">
      <div className="home-column">
        <AsyncPanel query={assets} name="drafts">
          {resume && <section className="studio-stack">
            <h2>Resume work</h2>
            <div className="resume">
              <Cover large asset={resume.asset} />
              <div>
                <Link className="row-title" to={projectPath(resume.asset.project_id)}>
                  {projectTitle(resume.asset.project_id) || resume.asset.title}
                </Link>
                <p>{kindLabel(resume.asset.kind)} · v{resume.version.version}{lastSceneLabel(resume.asset) ? ` · ${lastSceneLabel(resume.asset)}` : ""}</p>
                <p className="meta">Last {resume.version.created_by === "user" ? "edited" : "saved"} {dateLabel(resume.version.created_at)}</p>
                <Link className="quiet" to={assetPath(resume.asset)}>Continue editing</Link>
              </div>
            </div>
          </section>}
          {!!review?.length && <section>
            <h2>Needs review</h2>
            {review.map(asset => <div className="home-row" key={asset.id}>
              <Link className="row-title" to={projectPath(asset.project_id)}>{projectTitle(asset.project_id) || asset.title}</Link>
              <span className="meta">{kindLabel(asset.kind)} · v{asset.current_version}</span>
              <Link className="quiet" to={`${draftPath(asset.project_id)}#asset-${asset.id}`}>Open</Link>
            </div>)}
          </section>}
        </AsyncPanel>
        <AsyncPanel query={runs} name="research">
          {!!runs.data?.items.length && <section>
            <div className="action-row justify-between"><h2>Recent research</h2><Link className="quiet" to={paths.research}>Research history</Link></div>
            {runs.data.items.slice(0, 4).map(run => <div key={run.id} className="home-row">
              <Link className="row-title" to={reportPath(run.id, run.project_id)}>{run.topic}</Link>
              <span className="meta">{dateLabel(run.created_at)}</span><span>{formatStatus(run.status)}</span>
            </div>)}
          </section>}
        </AsyncPanel>
        {!resume && !runs.data?.total && !!projects.data?.length && <section>
          <h2>Projects</h2>
          {projects.data.slice(0, 4).map(p => <Link className="home-row row-title" key={p.id} to={projectPath(p.id)}>{p.title}</Link>)}
        </section>}
      </div>
      <div className="home-column">
        <AsyncPanel query={calendar} name="calendar">
          {upcoming && <section className="studio-stack">
            <h2>Upcoming</h2>
            <div>
              <p className="meta">{upcomingLabel(upcoming.scheduled_at, upcoming.timezone || "Asia/Kolkata")}</p>
              <p className="row-title">{upcoming.title || upcoming.platform}</p>
              <p className="meta">{upcoming.platform} · {upcoming.mode === "dry_run" || upcoming.status === "dry_run_scheduled" ? "Dry run" : formatStatus(upcoming.status)}</p>
            </div>
            <Link to={paths.calendar} className="quiet">View calendar</Link>
          </section>}
        </AsyncPanel>
        <AsyncPanel query={jobs} name="activity">
          {!!jobsList?.length && <section>
            <h2>Recent activity</h2>
            {jobsList.map(job => <article key={job.id} className="activity-item">
              <p>{job.kind} · {formatStatus(job.status)}</p>
              <p className="meta">{dateLabel(job.finished_at ?? job.started_at ?? job.created_at)}</p>
              {job.error && <p className="failure">{job.error}</p>}
            </article>)}
            <button className="quiet" onClick={activity}>{jobsList.some(job => job.error) ? "Inspect failure" : "View activity"}</button>
          </section>}
        </AsyncPanel>
      </div>
    </div>
  </section>;
}
