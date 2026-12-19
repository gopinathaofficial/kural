import { useEffect, useState } from "react";
import { fixturesEnabled } from "../api/client";

export type JobEvent = {
  id: string;
  kind: string;
  status: string;
  progress: number;
  error: string | null;
};

export function JobTray({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [jobs, setJobs] = useState<JobEvent[]>([]);

  useEffect(() => {
    if (fixturesEnabled()) return;
    const source = new EventSource("/api/jobs/events");
    source.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data) as JobEvent;
        setJobs((current) => {
          const next = current.filter((job) => job.id !== payload.id);
          if (payload.status === "done" || payload.status === "cancelled") return next;
          return [payload, ...next].slice(0, 12);
        });
      } catch {
        // ignore malformed events
      }
    };
    return () => source.close();
  }, []);

  if (!open) return null;
  const running = jobs.filter((job) => job.status === "queued" || job.status === "running");

  return (
    <div className="absolute right-0 top-10 z-30 w-80 rounded-lg border border-zinc-800 bg-zinc-950 p-3 shadow-xl">
      <div className="mb-2 flex items-center justify-between">
        <p className="text-sm font-medium">Jobs</p>
        <button type="button" className="text-xs text-zinc-500" onClick={onClose}>
          Close
        </button>
      </div>
      {running.length === 0 ? <p className="text-sm text-zinc-500">No running jobs.</p> : null}
      <ul className="space-y-2">
        {running.map((job) => (
          <li key={job.id} className="rounded border border-zinc-800 p-2">
            <div className="flex justify-between text-xs">
              <span className="font-mono">{job.kind}</span>
              <span>{Math.round((job.progress ?? 0) * 100)}%</span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded bg-zinc-800">
              <div className="h-full bg-sky-400" style={{ width: `${Math.round((job.progress ?? 0) * 100)}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
