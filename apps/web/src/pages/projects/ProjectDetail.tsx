import { useEffect, useState } from "react";
import { useParams } from "react-router";
import { Link } from "../../components/Link";
import { Badge, Button, EmptyState, ErrorState, LoadingState } from "../../components/ui";
import { LiveTab } from "../run/LiveTab";

type AssetCard = {
  id: string;
  kind: string;
  status: string;
  title: string;
  thumb_url?: string | null;
};

type ProjectDetailModel = {
  id: string;
  title: string;
  status: string;
  run_id?: string | null;
  report?: { summary?: string | null } | null;
  assets: AssetCard[];
};

export function ProjectDetail() {
  const { id } = useParams();
  const [project, setProject] = useState<ProjectDetailModel | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!id) return;
    const response = await fetch(`/api/projects/${encodeURIComponent(id)}`);
    if (!response.ok) throw new Error(await response.text());
    setProject((await response.json()) as ProjectDetailModel);
  };

  useEffect(() => {
    let cancelled = false;
    const tick = () => {
      load().catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load project");
      });
    };
    tick();
    const timer = window.setInterval(tick, 4000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [id]);

  const act = async (assetId: string, path: string) => {
    await fetch(`/api/assets/${encodeURIComponent(assetId)}/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: path === "regenerate" ? JSON.stringify({ instruction: "tighten the hook" }) : undefined });
    await load();
  };

  if (error) return <ErrorState title="Project" detail={error} />;
  if (!project) return <LoadingState />;

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">{project.title}</h1>
        <p className="text-sm text-zinc-500">{project.status}</p>
      </div>
      <div className="rounded-lg border border-zinc-800 p-4">
        <h2 className="text-sm font-medium">Research summary</h2>
        <p className="mt-2 text-sm text-zinc-300">{project.report?.summary || "Research is still running."}</p>
      </div>
      {project.assets.length === 0 ? (
        <EmptyState title="No assets yet" detail="The pack appears here after research finishes." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {project.assets.map((asset) => (
            <article key={asset.id} className="rounded-lg border border-zinc-800 p-3">
              {asset.thumb_url ? <img src={asset.thumb_url} alt="" className="mb-2 h-32 w-full rounded object-cover" /> : <div className="mb-2 h-32 rounded bg-zinc-900" />}
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-medium">{asset.title || asset.kind}</h3>
                <Badge className="border-zinc-700 text-zinc-300">{asset.kind}</Badge>
              </div>
              <p className="mt-1 text-xs text-zinc-500">{asset.status}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link to={asset.kind === "reel" ? `/editor/${asset.id}` : `/posts/${asset.id}`} className="text-xs text-sky-400">
                  Open
                </Link>
                <Button variant="ghost" onClick={() => void act(asset.id, "regenerate")}>
                  Regenerate
                </Button>
                <Button variant="ghost" onClick={() => void act(asset.id, "approve")}>
                  Approve
                </Button>
                <Button variant="ghost" onClick={() => void act(asset.id, "render")}>
                  Render
                </Button>
              </div>
            </article>
          ))}
        </div>
      )}
      {project.run_id ? <LiveTab runId={project.run_id} /> : null}
    </section>
  );
}
