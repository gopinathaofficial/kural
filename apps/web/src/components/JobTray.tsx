import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { studio, type Job } from "../api/studio";
import { formatStatus, formatWhen } from "../lib/format";
import { assetPath, projectPath, reportPath } from "../nav";
import { AsyncPanel } from "./Studio";

function group(job: Job) {
  if (job.error || ["failed", "error", "blocked"].includes(job.status)) return "Needs attention";
  if (["queued", "running", "pending"].includes(job.status)) return "Running";
  return "Finished";
}

export function JobTray({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  const jobs = useQuery({ ...studio.jobs, staleTime: 0 });
  const projects = useQuery(studio.projects);
  const assets = useQuery({ ...studio.assets, enabled: jobs.data?.some(job => !!job.payload?.asset_id) });
  const [openId, setOpenId] = useState<string | null>(null);
  const detail = useQuery({ ...studio.job(openId ?? ""), enabled: !!openId, staleTime: 0 });
  const events = useQuery({ ...studio.jobEvents(openId ?? ""), enabled: !!openId, staleTime: 0 });

  async function cancel(id: string) {
    await studio.cancelJob(id);
    void client.invalidateQueries({ queryKey: ["jobs"] });
    void client.invalidateQueries({ queryKey: ["job", id] });
  }

  return <AsyncPanel name="activity" query={jobs}>
    {jobs.data?.length === 0 && <p className="meta">No jobs yet.</p>}
    {["Running", "Needs attention", "Finished"].map(label => {
      const rows = jobs.data?.filter(job => group(job) === label);
      return rows?.length ? <section key={label}>
        <h3>{label}</h3>
        {rows.map(job => {
          const asset = assets.data?.find(row => row.id === job.payload?.asset_id);
          const project = job.payload?.project_id ?? asset?.project_id;
          const run = job.payload?.run_id;
          const version = job.payload?.reviewed_version;
          const target = run ? reportPath(run, project)
            : asset && (!version || version === asset.current_version)
              ? assetPath(asset) : project ? projectPath(project) : null;
          const title = projects.data?.find(row => row.id === project)?.title ?? project ?? run ?? job.kind;
          return <article className="activity-item" key={job.id}>
            {target ? <Link className="quiet" onClick={onClose} to={target}>{title}</Link> : <strong>{title}</strong>}
            <p>{job.kind}{version ? ` · v${version}` : ""} · {formatStatus(job.status)}
              {job.attempt != null ? ` · attempt ${job.attempt}` : ""}
              {label === "Running" && job.progress != null && ` · ${Math.round(job.progress * 100)}%`}</p>
            <p className="meta">{formatWhen(job.finished_at ?? job.started_at ?? job.created_at)}</p>
            {job.error && <p className="failure">{job.error}</p>}
            <div className="action-row">
              <button className="quiet" onClick={() => setOpenId(job.id)}>Inspect</button>
              {["queued", "running", "pending"].includes(job.status) &&
                <button className="quiet" onClick={() => void cancel(job.id)}>Cancel</button>}
            </div>
          </article>;
        })}
      </section> : null;
    })}
    {openId && <section className="studio-stack">
      <h3>Job events</h3>
      <AsyncPanel query={detail} name="job" />
      <AsyncPanel query={events} name="job events" />
      {detail.data && <p className="meta">Attempt {detail.data.attempt ?? "unavailable"} · {formatStatus(detail.data.status)}</p>}
      {events.data?.length === 0 && <p className="meta">No recorded events yet.</p>}
      {events.data?.map(event => <p key={event.event_id} className="meta">
        {formatWhen(event.created_at)} · {formatStatus(event.status)}
        {event.progress != null ? ` · ${Math.round(event.progress * 100)}%` : ""}
        {event.error ? ` · ${event.error}` : ""}
      </p>)}
    </section>}
  </AsyncPanel>;
}
