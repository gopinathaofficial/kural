import { useEffect, useState } from "react";
import { Badge, Button, EmptyState, ErrorState, LoadingState } from "../../components/ui";
import { formatStatus, formatWhen, statusTone } from "../../lib/format";

type QueueRow = {
  id: string;
  platform: string;
  format?: string | null;
  status: string;
  scheduled_at: string | null;
  attempts: number;
  error?: string | null;
  url?: string | null;
};

const FILTERS = ["", "scheduled", "publishing", "failed", "published"];

export function QueuePage() {
  const [status, setStatus] = useState("");
  const [rows, setRows] = useState<QueueRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    const query = status ? `?status=${encodeURIComponent(status)}` : "";
    fetch(`/api/queue${query}`)
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text());
        return (await response.json()) as QueueRow[];
      })
      .then((next) => {
        setRows(next);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load queue"));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  const act = async (id: string, action: "retry" | "publish-now") => {
    await fetch(`/api/posts/${id}/${action}`, { method: "POST" });
    load();
  };

  if (error) return <ErrorState title="Queue unavailable" detail={error} onRetry={load} />;
  if (!rows) return <LoadingState label="Loading queue…" />;

  return (
    <div>
      <h1 className="mb-3 text-lg font-semibold">Publish queue</h1>
      <div className="mb-3 flex gap-2">
        {FILTERS.map((item) => (
          <Button key={item || "all"} variant={status === item ? "primary" : "ghost"} onClick={() => setStatus(item)}>
            {item || "all"}
          </Button>
        ))}
      </div>
      {rows.length === 0 ? (
        <EmptyState title="Queue is empty" detail="Scheduled posts show up here." />
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-zinc-500">
            <tr>
              <th className="py-2">Platform</th>
              <th>Status</th>
              <th>When</th>
              <th>Attempts</th>
              <th>Error</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-zinc-800">
                <td className="py-2">
                  {row.platform} {row.format}
                </td>
                <td>
                  <Badge className={statusTone(row.status)}>{formatStatus(row.status)}</Badge>
                </td>
                <td>{formatWhen(row.scheduled_at)}</td>
                <td>{row.attempts}</td>
                <td className="max-w-xs truncate text-red-300">{row.error}</td>
                <td className="space-x-2">
                  <Button variant="ghost" onClick={() => void act(row.id, "retry")}>
                    Retry
                  </Button>
                  <Button variant="ghost" onClick={() => void act(row.id, "publish-now")}>
                    Publish now
                  </Button>
                  {row.url ? (
                    <a className="text-sky-400" href={row.url} target="_blank" rel="noreferrer">
                      Open
                    </a>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
