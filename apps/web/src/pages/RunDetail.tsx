import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, Navigate, useParams, useSearchParams } from "react-router";
import { studio } from "../api/studio";
import type { RunDetail as Run } from "../api/types";
import { ProjectHeader } from "../components/ProjectHeader";
import { AsyncPanel, NotFound, PageHeader } from "../components/Studio";
import { formatCost, formatStatus, formatWhen } from "../lib/format";
import { paths, projectPath, reportPath } from "../nav";
import { LiveTab } from "./run/LiveTab";
import { PublishTab } from "./run/PublishTab";
import { ResearchTab } from "./run/ResearchTab";
import { ScriptTab } from "./run/ScriptTab";
import { VideoTab } from "./run/VideoTab";

const active = ["queued", "running", "researching", "writing", "rendering", "generating"];
export function RunDetail() {
  const { projectId, runId = "" } = useParams();
  const [params] = useSearchParams();
  const detail = useQuery({
    ...studio.run(runId),
    refetchInterval: query => active.includes(query.state.data?.status ?? "") && query.state.dataUpdateCount < 40 ? 10_000 : false,
  });
  const run = detail.data;
  const project = useQuery({
    ...studio.project(projectId ?? ""),
    enabled: !!projectId,
    refetchInterval: query => active.includes(query.state.data?.status ?? "") && query.state.dataUpdateCount < 40 ? 10_000 : false,
  });
  if (!run) return <AsyncPanel query={detail} page name="Research run" />;
  if (projectId && run.projectId && run.projectId !== projectId) return <NotFound title="Research run not found in this project"
    to={projectPath(projectId)} label="Back to project" />;
  if (projectId && !run.projectId && project.data && project.data.run_id !== run.id) return <NotFound title="Research run not found in this project"
    to={projectPath(projectId)} label="Back to project" />;
  const tab = params.get("tab") ?? "research";
  if (!projectId && run.projectId && ["research", "live"].includes(tab)) {
    const next = new URLSearchParams(params);
    if (tab === "research") next.delete("tab");
    return <Navigate replace to={{ pathname: reportPath(run.id, run.projectId), search: next.toString() }} />;
  }
  if (projectId && !project.data) return <AsyncPanel query={project} page name="Project" />;
  const base = reportPath(run.id, projectId);
  const legacy = `/runs/${encodeURIComponent(run.id)}`;
  const refresh = async () => { await detail.refetch(); };
  return <section key={run.id} className="work-page studio-stack" data-run-id={run.id}>
    {project.data && projectId ?
      <ProjectHeader section="research" project={project.data} runId={run.id} status={run.status} audience={run.brief.audience} />
      : <>
        <Link className="quiet self-start" to={paths.research}>Research history</Link>
        <PageHeader title={run.topic} meta={formatStatus(run.status)} />
        {run.projectId && <Link className="quiet" to={projectPath(run.projectId)}>Choose project work</Link>}
      </>}
    <AsyncPanel query={detail} name="research" />
    {projectId && <AsyncPanel query={project} name="project" />}
    <div className="run-switch action-row">
      <div>Run: {formatWhen(run.createdAt)}
        <p className="meta"><code>{run.id}</code>{run.costUsd != null && ` · ${formatCost(run.costUsd)}`}</p>
      </div>
      <Link className="control" to={projectId ? `${projectPath(projectId)}/research` : paths.research}>Change</Link>
      {(!projectId || tab !== "research") && <Link className="quiet" aria-current={tab === "research" ? "page" : undefined} to={base}>Research</Link>}
      <Link className="quiet" to="?tab=live" aria-current={tab === "live" ? "page" : undefined}>Activity log</Link>
      {!projectId && ["script", "video", "publish"].map(name =>
        <Link className="quiet capitalize" key={name} to={`${legacy}?tab=${name}`} aria-current={tab === name ? "page" : undefined}>{name}</Link>)}
    </div>
    {project.data && project.data.title !== run.topic && <p className="reading">{run.topic}</p>}
    {run.error && <p role="alert" className="failure">{run.error}</p>}
    {active.includes(run.status) && <RunProgress run={run} refresh={refresh} />}
    {["error", "failed"].includes(run.status) && <p className="notice">
      Stage retry is unavailable. Inspect the activity log before starting a new project.
    </p>}
    {tab === "live" ? <LiveTab runId={run.id} /> :
      ["script", "video", "publish"].includes(tab) ? <LegacyWork run={run} tab={tab} refresh={refresh} /> :
      <ResearchTab run={run} />}
  </section>;
}

function RunProgress({ run, refresh }: { run: Run; refresh: () => Promise<void> }) {
  const client = useQueryClient();
  const jobs = useQuery({ ...studio.jobs, staleTime: 0 });
  const matches = jobs.data?.filter(job => job.kind === "run.research" && job.payload?.run_id === run.id &&
    ["queued", "running"].includes(job.status));
  const research = matches?.length === 1 ? matches[0] : null;
  const cancel = useMutation({
    mutationFn: studio.cancelJob,
    onSuccess: async () => {
      for (const key of ["jobs", "research", "project", "projects"]) void client.invalidateQueries({ queryKey: [key] });
      await refresh();
    },
  });
  return <div className="notice">
    <span role="status">{formatStatus(run.status)}{research?.progress != null && ` · ${Math.round(research.progress * 100)}%`}</span>
    {research ? <button className="quiet" disabled={cancel.isPending} onClick={() => {
      if (window.confirm("Cancel research for this run?")) cancel.mutate(research.id);
    }}>Cancel research</button> : jobs.data && <span> · No unique active research job to cancel.</span>}
    <button className="quiet" onClick={async () => { await refresh(); await jobs.refetch(); }}>Refresh progress</button>
    {jobs.error && <p role="alert">{jobs.error.message}</p>}
    {cancel.error && <p role="alert">{cancel.error.message}</p>}
  </div>;
}

function LegacyWork({ run, tab, refresh }: { run: Run; tab: string; refresh: () => Promise<void> }) {
  const [params] = useSearchParams();
  const scriptId = params.get("script");
  const renderId = params.get("render");
  const render = renderId ? run.renders?.find(row => row.id === renderId) ?? null : run.render;
  const selectedScript = tab === "script" ? scriptId : render?.scriptId ?? scriptId;
  const script = selectedScript ? run.scripts?.find(row => row.id === selectedScript) ?? null : run.script;
  if (tab !== "script" && !render && (renderId || (run.renders?.length ?? 0) > 1)) {
    return <section className="studio-stack"><h2>Choose a render for this run</h2>
      {run.renders?.map(item => <Link key={item.id} className="quiet" to={`?tab=${tab}&render=${encodeURIComponent(item.id)}`}>
        {item.id} · {formatStatus(item.status)}
      </Link>)}
    </section>;
  }
  if (!script && (!render || tab === "script") && (scriptId || (run.scripts?.length ?? 0) > 1)) {
    return <section className="studio-stack"><h2>Choose a script for this run</h2>
      {run.scripts?.map(item => <Link key={item.id} className="quiet" to={`?tab=${tab}&script=${encodeURIComponent(item.id)}`}>
        {item.id} · v{item.version}
      </Link>)}
    </section>;
  }
  const record = { ...run, script, render };
  if (tab === "script") return <>
    {script && <Link className="quiet self-start" to={`/editor/script/${encodeURIComponent(script.id)}`}>Open reel editor</Link>}
    <ScriptTab run={record} onChanged={refresh} />
  </>;
  return tab === "video" ? <VideoTab run={record} onChanged={refresh} />
    : <PublishTab key={render?.id} run={record} onChanged={refresh} />;
}
