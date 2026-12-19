import { DndContext, type DragEndEvent, useDraggable, useDroppable } from "@dnd-kit/core";
import { useEffect, useMemo, useState } from "react";
import { Badge, Button, EmptyState, ErrorState, LoadingState } from "../../components/ui";

type CalPost = {
  id: string;
  platform: string;
  format?: string | null;
  status: string;
  scheduled_at: string | null;
  title?: string;
  pillar?: string | null;
};

type Unscheduled = { id: string; title: string; kind: string; pillar?: string | null };

const PILLAR_COLOR: Record<string, string> = {
  frontend: "bg-blue-900",
  backend: "bg-emerald-900",
  system_design: "bg-violet-900",
  dsa: "bg-amber-900",
  ai_ml: "bg-pink-900",
  infra: "bg-sky-900",
  databases: "bg-red-900",
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (!response.ok) throw new Error(await response.text());
  return (await response.json()) as T;
}

function Chip({ post }: { post: CalPost }) {
  const { attributes, listeners, setNodeRef, transform } = useDraggable({ id: post.id, data: post });
  const style = transform ? { transform: `translate(${transform.x}px, ${transform.y}px)` } : undefined;
  return (
    <button
      ref={setNodeRef}
      style={style}
      className={`mb-1 block w-full truncate rounded px-1 py-0.5 text-left text-[11px] ${PILLAR_COLOR[post.pillar ?? ""] ?? "bg-zinc-800"}`}
      {...listeners}
      {...attributes}
    >
      {post.platform} · {post.title || post.format}
    </button>
  );
}

function DayCell({ day, posts, ghosts }: { day: Date; posts: CalPost[]; ghosts: string[] }) {
  const key = day.toISOString().slice(0, 10);
  const { setNodeRef, isOver } = useDroppable({ id: key });
  return (
    <div ref={setNodeRef} className={`min-h-24 border border-zinc-800 p-1 ${isOver ? "bg-zinc-900" : ""}`}>
      <p className="text-[11px] text-zinc-500">{day.getDate()}</p>
      {posts.map((post) => (
        <Chip key={post.id} post={post} />
      ))}
      {ghosts.map((slot) => (
        <p key={slot} className="text-[10px] text-zinc-600">
          {slot}
        </p>
      ))}
    </div>
  );
}

export function CalendarPage() {
  const [view, setView] = useState<"month" | "week">("week");
  const [posts, setPosts] = useState<CalPost[]>([]);
  const [unscheduled, setUnscheduled] = useState<Unscheduled[]>([]);
  const [balance, setBalance] = useState<Record<string, number>>({});
  const [slots, setSlots] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [cursor] = useState(() => new Date());

  const load = () => {
    const start = new Date(cursor);
    start.setDate(1);
    const end = new Date(cursor);
    end.setMonth(end.getMonth() + 1);
    Promise.all([
      api<{ posts: CalPost[]; unscheduled: Unscheduled[]; balance: { counts: Record<string, number> } }>(
        `/calendar?from=${start.toISOString()}&to=${end.toISOString()}`,
      ),
      api<{ slots: string[] }>("/calendar/suggest?platform=instagram"),
    ])
      .then(([cal, sug]) => {
        setPosts(cal.posts ?? []);
        setUnscheduled(cal.unscheduled ?? []);
        setBalance(cal.balance?.counts ?? {});
        setSlots(sug.slots ?? []);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load calendar"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let cancelled = false;
    const start = new Date(cursor);
    start.setDate(1);
    const end = new Date(cursor);
    end.setMonth(end.getMonth() + 1);
    Promise.all([
      api<{ posts: CalPost[]; unscheduled: Unscheduled[]; balance: { counts: Record<string, number> } }>(
        `/calendar?from=${start.toISOString()}&to=${end.toISOString()}`,
      ),
      api<{ slots: string[] }>("/calendar/suggest?platform=instagram"),
    ])
      .then(([cal, sug]) => {
        if (cancelled) return;
        setPosts(cal.posts ?? []);
        setUnscheduled(cal.unscheduled ?? []);
        setBalance(cal.balance?.counts ?? {});
        setSlots(sug.slots ?? []);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load calendar");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [cursor]);

  const days = useMemo(() => {
    const start = new Date(cursor);
    if (view === "week") {
      const day = start.getDay();
      start.setDate(start.getDate() - ((day + 6) % 7));
      return Array.from({ length: 7 }, (_, i) => {
        const next = new Date(start);
        next.setDate(start.getDate() + i);
        return next;
      });
    }
    const first = new Date(start.getFullYear(), start.getMonth(), 1);
    const pad = (first.getDay() + 6) % 7;
    const begin = new Date(first);
    begin.setDate(1 - pad);
    return Array.from({ length: 42 }, (_, i) => {
      const next = new Date(begin);
      next.setDate(begin.getDate() + i);
      return next;
    });
  }, [cursor, view]);

  const onDragEnd = async (event: DragEndEvent) => {
    const postId = String(event.active.id);
    const day = event.over?.id ? String(event.over.id) : "";
    if (!day) return;
    const at = new Date(`${day}T19:00:00+05:30`);
    if (unscheduled.some((item) => item.id === postId)) {
      const asset = unscheduled.find((item) => item.id === postId);
      await api("/calendar", {
        method: "POST",
        body: JSON.stringify({
          asset_id: postId,
          platform: asset?.kind === "thread" ? "x" : "instagram",
          format: asset?.kind === "reel" ? "reel" : "image",
          at: at.toISOString(),
        }),
      });
    } else {
      await api(`/calendar/${postId}`, { method: "PATCH", body: JSON.stringify({ at: at.toISOString() }) });
    }
    load();
  };

  if (loading) return <LoadingState label="Loading calendar…" />;
  if (error) return <ErrorState title="Calendar unavailable" detail={error} onRetry={load} />;

  return (
    <DndContext onDragEnd={(event) => void onDragEnd(event)}>
      <div className="flex gap-4">
        <div className="min-w-0 flex-1">
          <div className="mb-3 flex items-center gap-2">
            <h1 className="text-lg font-semibold">Calendar</h1>
            <Badge className="border-zinc-700 text-zinc-400">Asia/Kolkata</Badge>
            <Button variant="ghost" onClick={() => setView(view === "week" ? "month" : "week")}>
              {view === "week" ? "Month" : "Week"}
            </Button>
            <Button
              onClick={() =>
                void api("/calendar/autofill", {
                  method: "POST",
                  body: JSON.stringify({ week_start: days[0]?.toISOString() }),
                }).then(load)
              }
            >
              Auto-fill week
            </Button>
          </div>
          <div className={`grid gap-1 ${view === "week" ? "grid-cols-7" : "grid-cols-7"}`}>
            {days.map((day) => {
              const key = day.toISOString().slice(0, 10);
              const dayPosts = posts.filter((post) => (post.scheduled_at ?? "").slice(0, 10) === key);
              const ghosts = slots.filter((slot) => slot.slice(0, 10) === key).map((slot) => slot.slice(11, 16));
              return <DayCell key={key} day={day} posts={dayPosts} ghosts={ghosts} />;
            })}
          </div>
          <div className="mt-4">
            <p className="mb-1 text-xs uppercase tracking-wide text-zinc-500">Pillar balance</p>
            <div className="flex flex-wrap gap-2">
              {Object.entries(balance).map(([pillar, count]) => (
                <Badge key={pillar} className="border-zinc-700">
                  {pillar}: {count}
                </Badge>
              ))}
            </div>
          </div>
        </div>
        <aside className="w-56 shrink-0">
          <p className="mb-2 text-sm font-medium">Unscheduled approved</p>
          {unscheduled.length === 0 ? (
            <EmptyState title="None" detail="Approved assets appear here." />
          ) : (
            unscheduled.map((asset) => <Chip key={asset.id} post={{ id: asset.id, platform: asset.kind, status: "approved", scheduled_at: null, title: asset.title, pillar: asset.pillar }} />)
          )}
        </aside>
      </div>
    </DndContext>
  );
}
