import { useEffect, useState } from "react";
import { getClient } from "../../api/client";
import type { ConnectionStatus, RunEvent } from "../../api/types";
import { EmptyState, LoadingState } from "../../components/ui";
import { formatWhen } from "../../lib/format";

export function LiveTab({ runId }: { runId: string }) {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [connection, setConnection] = useState<ConnectionStatus>("connecting");

  useEffect(() => {
    const stop = getClient().subscribeEvents(
      runId,
      (event) => {
        setEvents((prev) => (prev.some((item) => item.id === event.id) ? prev : [...prev, event]));
      },
      setConnection,
    );
    return stop;
  }, [runId]);

  return (
    <section>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-medium text-zinc-200">Event timeline</h2>
        <p className="font-mono text-[11px] uppercase tracking-wide text-zinc-500" data-testid="sse-status">
          {connection === "open" ? "live" : connection}
        </p>
      </div>

      {connection === "connecting" && events.length === 0 ? <LoadingState label="Connecting to event stream…" /> : null}

      {events.length === 0 && connection !== "connecting" ? (
        <EmptyState title="No events yet" detail="Node start, end, log, and progress events will land here." />
      ) : null}

      {events.length > 0 ? (
        <ol data-testid="event-timeline" className="space-y-1 rounded-lg border border-zinc-800 p-2">
          {events.map((event) => (
            <li key={event.id} className="grid grid-cols-[7.5rem_7rem_1fr] gap-2 rounded px-2 py-1.5 text-sm hover:bg-zinc-900">
              <span className="font-mono text-[11px] text-zinc-500">{formatWhen(event.ts)}</span>
              <span className="font-mono text-[11px] text-sky-300">{event.node ?? event.type}</span>
              <span className="text-zinc-300">
                <span className="mr-2 font-mono text-[11px] uppercase text-zinc-500">{event.type}</span>
                {event.message ?? event.status ?? "—"}
                {event.progress != null ? (
                  <span className="ml-2 font-mono text-[11px] text-zinc-500">{Math.round(event.progress * 100)}%</span>
                ) : null}
              </span>
            </li>
          ))}
        </ol>
      ) : null}

      {connection === "reconnecting" ? (
        <p className="mt-2 text-xs text-amber-300">Stream dropped. Reconnecting…</p>
      ) : null}
    </section>
  );
}
