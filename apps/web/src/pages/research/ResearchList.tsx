import { useEffect, useMemo, useState } from "react";
import { getClient } from "../../api/client";
import type { RunDetail, RunSummary } from "../../api/types";
import { Link } from "../../components/Link";
import { Badge, EmptyState, ErrorState, LoadingState } from "../../components/ui";
import { formatStatus, formatWhen, statusTone } from "../../lib/format";

const SOURCE_TYPES = [
  "web",
  "reddit",
  "github",
  "hn",
  "youtube",
  "stackoverflow",
  "devto",
  "arxiv",
  "hf_papers",
  "lobsters",
  "rss",
  "x",
  "linkedin",
];

export function ResearchList() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [details, setDetails] = useState<Record<string, RunDetail>>({});
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getClient()
      .listRuns()
      .then(async (next) => {
        if (cancelled) return;
        setRuns(next);
        const loaded: Record<string, RunDetail> = {};
        await Promise.all(
          next.slice(0, 20).map(async (run) => {
            try {
              loaded[run.id] = await getClient().getRun(run.id);
            } catch {
              // keep the summary even if detail fails
            }
          }),
        );
        if (!cancelled) setDetails(loaded);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load research");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const visible = useMemo(() => {
    if (!runs) return [];
    if (!filter) return runs;
    return runs.filter((run) =>
      (details[run.id]?.sources ?? []).some((source) => (source.sourceType ?? "web") === filter),
    );
  }, [runs, details, filter]);

  if (error) return <ErrorState title="Could not load research" detail={error} />;
  if (!runs) return <LoadingState label="Loading research runs…" />;

  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Research</h1>
        <p className="text-sm text-zinc-500">Past runs with source-type filters.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={`rounded-full border px-2 py-0.5 text-xs ${filter === null ? "border-sky-500 text-sky-300" : "border-zinc-700 text-zinc-400"}`}
          onClick={() => setFilter(null)}
        >
          all
        </button>
        {SOURCE_TYPES.map((kind) => (
          <button
            key={kind}
            type="button"
            className={`rounded-full border px-2 py-0.5 text-xs ${filter === kind ? "border-sky-500 text-sky-300" : "border-zinc-700 text-zinc-400"}`}
            onClick={() => setFilter(kind)}
          >
            {kind}
          </button>
        ))}
      </div>
      {visible.length === 0 ? (
        <EmptyState title="No matching runs" detail="Start a run or clear the source filter." />
      ) : (
        <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
          {visible.map((run) => (
            <li key={run.id} className="flex items-center justify-between gap-3 px-3 py-2">
              <div>
                <Link to={`/runs/${run.id}`} className="text-sm text-sky-300 hover:text-sky-200">
                  {run.topic}
                </Link>
                <p className="font-mono text-[11px] text-zinc-500">{formatWhen(run.createdAt)}</p>
              </div>
              <Badge className={statusTone(run.status)}>{formatStatus(run.status)}</Badge>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
