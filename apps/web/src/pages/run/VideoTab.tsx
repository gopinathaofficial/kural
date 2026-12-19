import { useState } from "react";
import { getClient } from "../../api/client";
import type { RunDetail } from "../../api/types";
import { Badge, Button, EmptyState } from "../../components/ui";
import { formatStatus, statusTone } from "../../lib/format";

export function VideoTab({ run, onChanged }: { run: RunDetail; onChanged: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const render = run.render;

  const rerender = async () => {
    if (!run.script) return;
    setBusy(true);
    setError(null);
    try {
      await getClient().renderScript(run.script.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-render failed");
    } finally {
      setBusy(false);
    }
  };

  if (!render) {
    return (
      <div className="space-y-3">
        <EmptyState title="No render yet" detail="Approve the script or start a re-render once a script exists." />
        {run.script ? (
          <Button disabled={busy} onClick={() => void rerender()}>
            {busy ? "Rendering…" : "Re-render"}
          </Button>
        ) : null}
        {error ? <p className="text-sm text-red-400">{error}</p> : null}
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
      <div>
        {render.mp4Url ? (
          <video
            data-testid="reel-video"
            className="w-full rounded-lg bg-black"
            controls
            playsInline
            src={render.mp4Url}
            poster={render.thumbUrl ?? undefined}
          />
        ) : (
          <EmptyState title="Video file missing" detail="The render has no mp4 path yet." />
        )}
        <div className="mt-3 flex items-center gap-2">
          <Badge className={statusTone(render.status)}>{formatStatus(render.status)}</Badge>
          {render.progress != null ? (
            <span className="font-mono text-xs text-zinc-500">{Math.round(render.progress * 100)}%</span>
          ) : null}
        </div>
      </div>

      <div className="space-y-4">
        <section>
          <h2 className="text-sm font-medium text-zinc-200">QA report</h2>
          {!render.qa ? (
            <p className="mt-2 text-sm text-zinc-500">No QA report on this render.</p>
          ) : (
            <div className="mt-2 space-y-2">
              <p className="text-sm text-zinc-300">
                Overall: {render.qa.passed == null ? "unknown" : render.qa.passed ? "passed" : "failed"}
              </p>
              {render.qa.checks.length === 0 ? (
                <p className="text-sm text-zinc-500">No individual checks were returned.</p>
              ) : (
                <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
                  {render.qa.checks.map((check) => (
                    <li key={check.name} className="flex items-start justify-between gap-3 px-3 py-2 text-sm">
                      <div>
                        <p className="text-zinc-200">{check.name}</p>
                        {check.detail ? <p className="text-xs text-zinc-500">{check.detail}</p> : null}
                      </div>
                      <span className={check.passed ? "text-emerald-300" : check.passed === false ? "text-red-300" : "text-zinc-500"}>
                        {check.passed == null ? "—" : check.passed ? "pass" : "fail"}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>

        <Button variant="ghost" disabled={busy || !run.script} onClick={() => void rerender()}>
          {busy ? "Rendering…" : "Re-render"}
        </Button>
        {error ? <p className="text-sm text-red-400">{error}</p> : null}
      </div>
    </div>
  );
}
