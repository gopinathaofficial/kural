import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import { studio, type Asset } from "../../api/studio";
import { Cover } from "../../components/Cover";
import { ProjectHeader } from "../../components/ProjectHeader";
import { AsyncPanel, Overlay, Pagination } from "../../components/Studio";
import { formatStatus, formatWhen } from "../../lib/format";
import { useFilters } from "../../lib/router";
import { excerpt, kindLabel, regenerateScopes, syntheticResearchText } from "../../lib/work";
import { AnalyticsPage } from "../analytics/Analytics";
import { assetPath, paths, projectPath, reportPath } from "../../nav";

export function ProjectDetail({ section = "overview" }: { section?: string }) {
  const { projectId = "" } = useParams();
  const query = useQuery({
    ...studio.project(projectId),
    refetchInterval: q => ["researching", "generating"].includes(q.state.data?.status ?? "") && q.state.dataUpdateCount < 40 ? 10_000 : false,
  });
  const project = query.data;
  const attached = useQuery({ ...studio.projectMedia(projectId), enabled: !!projectId && section === "overview" });
  const { hash } = useLocation();
  useEffect(() => {
    if (project && hash) document.getElementById(hash.slice(1))?.focus();
  }, [hash, project]);
  if (!project) return <AsyncPanel query={query} name="Project" page />;
  return <section className="work-page studio-stack">
    <ProjectHeader project={project} section={section} />
    <AsyncPanel query={query} name="project" />
    {section === "overview" && <div className="home-grid">
      <div className="home-column">
        <section>
          <h2>Brief</h2>
          <p className="reading">{[project.brief?.source?.value ?? project.brief?.topic, project.brief?.angle].filter(Boolean).join(" · ")}</p>
          <p className="meta">{[project.brief?.audience, project.brief?.formats?.map(kindLabel).join(" · ")].filter(Boolean).join(" · ")}</p>
          {project.run?.error && <p role="alert" className="failure">{project.run.error}</p>}
          {project.report?.summary && !syntheticResearchText(project.report.summary)
            && <p className="reading">{project.report.summary}</p>}
          <Link className="quiet" to={`${projectPath(projectId)}/research`}>Choose a research run</Link>
        </section>
        <section>
          <h2>Attached media</h2>
          <AsyncPanel query={attached} name="attached media" />
          {attached.data?.media.length === 0 && <p className="meta">No library files are attached to this project.</p>}
          {attached.data?.media.map(item => <Link key={item.id} className="home-row" to={`/media/${item.id}`}>
            <span className="row-title">{item.filename}</span>
            <span className="meta">{item.kind}</span>
          </Link>)}
        </section>
      </div>
      <div className="home-column">
        <section>
          <h2>Next step</h2>
          <p>{project.run?.error ? "Resolve the failed research run before drafting."
            : ["researching", "generating"].includes(project.status) ? "Research or drafting is still running."
            : project.assets.some(asset => !["approved", "rendered", "scheduled"].includes(asset.status)) ? "Review the saved drafts."
            : project.assets.length ? "Rendered drafts can be prepared for dry-run delivery."
            : "No drafts are saved yet."}</p>
        </section>
      </div>
    </div>}
    {section === "research" && <RunChooser projectId={projectId} />}
    {(section === "overview" || section === "drafts") && <section>
      <h2>Drafts</h2>
      {!project.assets.length && <p className="meta">
        {["researching", "generating"].includes(project.status) ? "Drafts are pending. Check research and activity for progress." : "No drafts saved for this project."}
      </p>}
      {project.assets.map(asset => <Draft key={asset.id} asset={asset} />)}
    </section>}
    {section === "publishing" && <Publishing projectId={projectId} assets={project.assets} />}
    {section === "results" && <AnalyticsPage projectId={projectId} />}
  </section>;
}

function RunChooser({ projectId }: { projectId: string }) {
  const { page, change } = useFilters();
  const history = useQuery(studio.history({ projectId, page }));
  const rows = history.data?.items.filter(run => run.project_id === projectId);
  return <section className="studio-stack">
    <h2>Choose a run</h2>
    <AsyncPanel name="research" query={history}>
      {rows?.map(run => <Link key={run.id} className="quiet" to={reportPath(run.id, projectId)}>
        {run.topic} · {formatWhen(run.created_at)} · {formatStatus(run.status)} · {run.id}
      </Link>)}
      {!rows?.length && history.data && <p>No matching runs on this page of research history.</p>}
      {history.data && history.data.total > history.data.page_size && <>
        <Pagination page={page} total={history.data.total} size={history.data.page_size} change={change} />
      </>}
    </AsyncPanel>
  </section>;
}

function Publishing({ projectId, assets }: { projectId: string; assets: Asset[] }) {
  const queue = useQuery(studio.queue());
  const ids = new Set(assets.map(asset => asset.id));
  const rows = (queue.data ?? []).filter(row => row.asset_id && ids.has(row.asset_id));
  const ready = assets.filter(asset => ["approved", "rendered"].includes(asset.status) || asset.approved);
  return <section className="studio-stack">
    <h2>Publishing</h2>
    <p className="meta">Dry-run deliveries freeze the approved revision. Nothing goes live from this screen.</p>
    <h3>Ready revisions</h3>
    {ready.length === 0 && <p className="meta">No approved revisions yet. Review a draft first.</p>}
    {ready.map(asset => <div key={asset.id} className="home-row">
      <span className="row-title">{asset.title}</span>
      <span className="meta">v{asset.current_version} · {asset.kind}</span>
      <Link className="quiet" to={paths.calendar}>Prepare delivery</Link>
    </div>)}
    <h3>Scheduled and history</h3>
    <AsyncPanel query={queue} name="deliveries">
      {rows.length === 0 && <p className="meta">No deliveries for this project.</p>}
      {rows.map(row => <article key={row.id} className="home-row">
        <span className="row-title">{row.platform} {row.format}</span>
        <span className="meta">{row.status} · {row.scheduled_at ?? "Unscheduled"}</span>
      </article>)}
    </AsyncPanel>
    <Link className="quiet" to={paths.calendar}>Open calendar</Link>
    <span className="sr-only">{projectId}</span>
  </section>;
}

function Draft({ asset }: { asset: Asset }) {
  const client = useQueryClient();
  const [action, setAction] = useState<"regenerate" | "approve" | "render" | null>(null);
  const [instruction, setInstruction] = useState("");
  const scopes = regenerateScopes(asset);
  const [part, setPart] = useState(scopes[0]?.part ?? 0);
  const [proposal, setProposal] = useState<{ jobId: string; before: unknown; after: unknown } | null>(null);
  const mutation = useMutation({
    mutationFn: async () => {
      const current = await client.fetchQuery({ ...studio.asset(asset.id), staleTime: 0 });
      if (current.current_version !== asset.current_version) throw new Error("The draft changed. Close and reload before continuing.");
      const queued = await studio.assetAction(asset.id, "regenerate", {
        instruction, part, expected_version: asset.current_version,
      });
      if (!queued.job_id) throw new Error("Regenerate did not return a job.");
      const job = await studio.waitJob(queued.job_id);
      if (job.status !== "done" || job.result?.status !== "proposed" || !job.result.after) {
        throw new Error(job.error || "Regenerate did not produce a scoped proposal.");
      }
      return { jobId: queued.job_id, before: job.result.before, after: job.result.after };
    },
    onSuccess: result => { if (result) setProposal(result); },
  });
  const decide = useMutation({
    mutationFn: async (decision: "accept" | "reject") => {
      if (!proposal) return;
      return studio.decideRegenerate(asset.id, decision, {
        job_id: proposal.jobId, expected_version: asset.current_version,
      });
    },
    onSuccess: () => {
      setProposal(null);
      setAction(null);
      for (const key of ["assets", "asset", "project", "jobs"]) void client.invalidateQueries({ queryKey: [key] });
    },
  });
  const label = `${kindLabel(asset.kind)} · v${asset.current_version}`;
  const close = () => {
    if (mutation.isPending || decide.isPending) return;
    setAction(null); setProposal(null); mutation.reset(); decide.reset();
  };
  return <article className="draft-row">
    <Cover asset={asset} />
    <div>
      <Link id={`asset-${asset.id}`} className="row-title" to={assetPath(asset)}>{asset.title || label}</Link>
      <p className="meta">{label} · {formatStatus(asset.status)}</p>
      <p className="line-clamp-2">{excerpt(asset)}</p>
      <div className="action-row">
        <Link className="quiet" to={assetPath(asset)}>{asset.kind === "reel" ? "Edit reel" : asset.kind === "carousel" ? "Edit slides" : "Edit draft"}</Link>
        <button className="quiet" onClick={() => { setPart(scopes[0]?.part ?? 0); setAction("regenerate"); }}>Regenerate</button>
        {!["approved", "rendered", "scheduled"].includes(asset.status) ? <Link className="quiet" to={assetPath(asset)}>Review</Link>
          : ["carousel", "image_post", "linkedin_doc", "thumbnail", "reel"].includes(asset.kind) &&
            <Link className="quiet" to={assetPath(asset)}>Review render</Link>}
      </div>
    </div>
    {action && <Overlay kind="dialog" title={`Regenerate ${label}`} onClose={close}>
      {!proposal ? <>
        <label>Scope<select value={part} onChange={e => setPart(Number(e.target.value))}>
          {scopes.map(scope => <option key={scope.part} value={scope.part}>{scope.label}</option>)}
        </select></label>
        <label>Instruction<textarea value={instruction} onChange={e => setInstruction(e.target.value)} /></label>
        <p>Only the selected scene, slide, or hook changes. Other content and earlier revisions stay.</p>
        {mutation.isPending && <p role="status">Rewriting the selected part…</p>}
        {mutation.error && <p role="alert" className="failure">{mutation.error.message}</p>}
        <Link className="quiet" to={assetPath(asset)}>Open editor to review the full draft</Link>
        <button className="control primary" disabled={mutation.isPending || !instruction.trim()}
          onClick={() => mutation.mutate()}>Preview rewrite</button>
      </> : <>
        <h3>Before</h3>
        <pre className="reading">{JSON.stringify(proposal.before, null, 2)}</pre>
        <h3>After</h3>
        <pre className="reading">{JSON.stringify(proposal.after, null, 2)}</pre>
        {decide.error && <p role="alert" className="failure">{decide.error.message}</p>}
        <div className="action-row">
          <button className="control" disabled={decide.isPending} onClick={() => decide.mutate("reject")}>Reject</button>
          <button className="control primary" disabled={decide.isPending} onClick={() => decide.mutate("accept")}>Accept rewrite</button>
        </div>
      </>}
    </Overlay>}
  </article>;
}
