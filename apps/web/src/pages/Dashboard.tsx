import { useEffect, useState } from "react";
import { getClient } from "../api/client";
import type { RunSummary } from "../api/types";
import { Link } from "../components/Link";
import { Badge, EmptyState, ErrorState, LoadingState } from "../components/ui";
import { formatCost, formatStatus, formatWhen, statusTone } from "../lib/format";

export function Dashboard() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getClient()
      .listRuns()
      .then((next) => {
        if (cancelled) return;
        setRuns(next);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load runs");
      });
    return () => {
      cancelled = true;
    };
  }, [reload]);

  useEffect(() => {
    const timer = window.setInterval(() => setReload((value) => value + 1), 5000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <section>
      <div className="mb-4 flex items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Runs</h1>
          <p className="text-sm text-zinc-500">Research, script, render, and publish from one queue.</p>
        </div>
        <Link
          to="/runs/new"
          className="inline-flex items-center rounded-md bg-sky-500 px-3 py-1.5 text-sm font-medium text-zinc-950 hover:bg-sky-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          New run
        </Link>
      </div>

      {error ? <ErrorState title="Could not load runs" detail={error} onRetry={() => setReload((value) => value + 1)} /> : null}
      {!error && runs === null ? <LoadingState label="Loading runs…" /> : null}
      {!error && runs && runs.length === 0 ? (
        <EmptyState
          title="No runs yet"
          detail="Create a run to start research and script generation."
          action={
            <Link to="/runs/new" className="text-sm text-sky-400 hover:text-sky-300">
              Start a run
            </Link>
          }
        />
      ) : null}
      {!error && runs && runs.length > 0 ? (
        <ul className="divide-y divide-zinc-800 overflow-hidden rounded-lg border border-zinc-800">
          {runs.map((run) => (
            <li key={run.id}>
              <Link to={`/runs/${run.id}`} className="flex items-center gap-3 px-3 py-2.5 hover:bg-zinc-900">
                <div className="h-14 w-8 shrink-0 overflow-hidden rounded bg-zinc-800">
                  {run.thumbUrl ? (
                    <img src={run.thumbUrl} alt="" className="h-full w-full object-cover" />
                  ) : (
                    <div className="flex h-full items-center justify-center font-mono text-[10px] text-zinc-600">9:16</div>
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-zinc-100">{run.topic}</p>
                  <p className="font-mono text-[11px] text-zinc-500">
                    {run.id} · {formatWhen(run.createdAt)}
                  </p>
                </div>
                <Badge className={statusTone(run.status)}>{formatStatus(run.status)}</Badge>
                <span className="w-20 text-right font-mono text-xs text-zinc-400">{formatCost(run.costUsd)}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
