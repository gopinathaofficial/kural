import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { request } from "../../api/http";
import { studio } from "../../api/studio";
import { AsyncPanel, PageHeader } from "../../components/Studio";
import { formatStatus, formatWhen } from "../../lib/format";

const FILTERS = ["", "dry_run_scheduled", "dry_run_published", "needs_reconciliation", "scheduled", "failed", "published"];

export function QueuePage() {
  const client = useQueryClient();
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const queue = useQuery(studio.queue(status));

  async function act(id: string, action: "retry" | "publish-now") {
    setError("");
    try {
      await request(`/posts/${encodeURIComponent(id)}/${action}`, { method: "POST" });
      await client.invalidateQueries({ queryKey: ["queue"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "The delivery action was refused.");
    }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Queue" />
    <div className="action-row">{FILTERS.map(item =>
      <button key={item || "all"} className="tool-tab" aria-pressed={status === item} onClick={() => setStatus(item)}>
        {item ? formatStatus(item) : "All"}
      </button>)}</div>
    {error && <p role="alert" className="failure">{error}</p>}
    <AsyncPanel query={queue} name="queue">
      {queue.data?.length === 0 && <p className="notice">No deliveries in this filter.</p>}
      {queue.data?.map(row => <article key={row.id} className="home-row">
        <div>
          <p className="row-title">{row.platform} {row.format}</p>
          <p className="meta">{formatStatus(row.status)} · {formatWhen(row.scheduled_at)} · attempts {row.attempts}</p>
          {row.error && <p className="failure">{row.error}</p>}
        </div>
        <div className="action-row">
          <button className="quiet" onClick={() => void act(row.id, "retry")}>Retry</button>
          <button className="quiet" onClick={() => void act(row.id, "publish-now")}>Publish now</button>
          {row.url && <a className="quiet" href={row.url} target="_blank" rel="noreferrer">Open</a>}
        </div>
      </article>)}
    </AsyncPanel>
  </section>;
}
