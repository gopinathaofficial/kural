import { useEffect, useState } from "react";
import { getClient } from "../api/client";
import type { RunDetail as RunDetailModel } from "../api/types";
import { Link } from "../components/Link";
import { Badge, ErrorState, LoadingState, Tabs } from "../components/ui";
import { formatCost, formatStatus, formatWhen, statusTone } from "../lib/format";
import { readTab, writeTab } from "../lib/router";
import { LiveTab } from "./run/LiveTab";
import { PublishTab } from "./run/PublishTab";
import { ResearchTab } from "./run/ResearchTab";
import { ScriptTab } from "./run/ScriptTab";
import { VideoTab } from "./run/VideoTab";

const TABS = [
  { id: "live", label: "Live" },
  { id: "research", label: "Research" },
  { id: "script", label: "Script" },
  { id: "video", label: "Video" },
  { id: "publish", label: "Publish" },
];

export function RunDetail({ runId }: { runId: string }) {
  const [run, setRun] = useState<RunDetailModel | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState(readTab);
  const [reload, setReload] = useState(0);

  const load = async () => {
    try {
      setRun(await getClient().getRun(runId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load run");
    }
  };

  useEffect(() => {
    let cancelled = false;
    const fetchRun = () => {
      getClient()
        .getRun(runId)
        .then((next) => {
          if (cancelled) return;
          setRun(next);
          setError(null);
        })
        .catch((err: unknown) => {
          if (cancelled) return;
          setError(err instanceof Error ? err.message : "Failed to load run");
        });
    };
    fetchRun();
    const timer = window.setInterval(fetchRun, 1500);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [runId, reload]);

  const changeTab = (next: string) => {
    setTab(next);
    writeTab(next);
  };

  if (error && !run) {
    return (
      <div className="space-y-3">
        <Link to="/" className="text-sm text-sky-400">
          Back to runs
        </Link>
        <ErrorState title="Could not load run" detail={error} onRetry={() => setReload((value) => value + 1)} />
      </div>
    );
  }

  if (!run) return <LoadingState label="Loading run…" />;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/" className="text-xs text-zinc-500 hover:text-zinc-300">
            Runs
          </Link>
          <h1 className="text-xl font-semibold tracking-tight">{run.topic}</h1>
          <p className="font-mono text-[11px] text-zinc-500">
            {run.id} · {formatWhen(run.createdAt)} · {formatCost(run.costUsd)}
          </p>
        </div>
        <Badge className={statusTone(run.status)}>{formatStatus(run.status)}</Badge>
      </div>

      {error ? <p className="text-sm text-amber-300">Refresh failed: {error}</p> : null}

      <Tabs tabs={TABS} value={tab} onChange={changeTab} />

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "live" ? <LiveTab key={run.id} runId={run.id} /> : null}
        {tab === "research" ? <ResearchTab run={run} /> : null}
        {tab === "script" ? <ScriptTab run={run} onChanged={load} /> : null}
        {tab === "video" ? <VideoTab run={run} onChanged={load} /> : null}
        {tab === "publish" ? <PublishTab key={run.script?.id ?? "none"} run={run} onChanged={load} /> : null}
      </div>
    </section>
  );
}
