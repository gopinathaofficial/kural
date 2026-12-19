import {
  DndContext,
  PointerSensor,
  closestCorners,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { SortableContext, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useEffect, useMemo, useState } from "react";
import { Badge, Button, EmptyState, ErrorState, LoadingState, Select } from "../../components/ui";

type Idea = {
  id: string;
  title: string;
  summary: string;
  pillar: string | null;
  status: string;
  score: { novelty?: number; pillar_fit?: number; hook?: number; evergreen?: number; total?: number };
  sources: { source_type: string; url: string; title: string }[];
  position: number;
};

const COLUMNS = [
  { id: "new", label: "New" },
  { id: "shortlisted", label: "Shortlisted" },
  { id: "researching", label: "Researching" },
  { id: "in_production", label: "In production" },
  { id: "published", label: "Published" },
] as const;

const PILLARS = ["frontend", "backend", "system_design", "dsa", "ai_ml", "infra", "databases"];

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) throw new Error(await response.text());
  return (await response.json()) as T;
}

export function IdeasBoard() {
  const [ideas, setIdeas] = useState<Idea[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pillar, setPillar] = useState("");
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const load = () => {
    const query = pillar ? `?pillar=${encodeURIComponent(pillar)}` : "";
    api<Idea[]>(`/ideas${query}`)
      .then((next) => {
        setIdeas(next);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load ideas");
      });
  };

  useEffect(() => {
    let cancelled = false;
    const query = pillar ? `?pillar=${encodeURIComponent(pillar)}` : "";
    api<Idea[]>(`/ideas${query}`)
      .then((next) => {
        if (cancelled) return;
        setIdeas(next);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load ideas");
      });
    return () => {
      cancelled = true;
    };
  }, [pillar]);

  const grouped = useMemo(() => {
    const map: Record<string, Idea[]> = {};
    for (const column of COLUMNS) map[column.id] = [];
    for (const idea of ideas ?? []) {
      if (map[idea.status]) map[idea.status].push(idea);
    }
    for (const column of COLUMNS) {
      map[column.id].sort((a, b) => a.position - b.position);
    }
    return map;
  }, [ideas]);

  const onDragEnd = async (event: DragEndEvent) => {
    const ideaId = String(event.active.id);
    const overId = event.over ? String(event.over.id) : "";
    if (!overId) return;
    const destColumn = COLUMNS.some((column) => column.id === overId)
      ? overId
      : ideas?.find((idea) => idea.id === overId)?.status;
    if (!destColumn) return;
    const columnIdeas = (grouped[destColumn] ?? []).filter((idea) => idea.id !== ideaId);
    const overIndex = columnIdeas.findIndex((idea) => idea.id === overId);
    const position = overIndex >= 0 ? overIndex : columnIdeas.length;
    setIdeas((current) =>
      (current ?? []).map((idea) =>
        idea.id === ideaId ? { ...idea, status: destColumn, position } : idea,
      ),
    );
    await api(`/ideas/${encodeURIComponent(ideaId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status: destColumn, position }),
    });
    load();
  };

  const scanNow = async () => {
    await api("/radar/scan", { method: "POST", body: JSON.stringify({}) });
    load();
  };

  const startProject = async (id: string) => {
    await api(`/ideas/${encodeURIComponent(id)}/project`, {
      method: "POST",
      body: JSON.stringify({ formats: ["reel"] }),
    });
    load();
  };

  if (error && !ideas) {
    return <ErrorState title="Could not load ideas" detail={error} onRetry={() => void load()} />;
  }
  if (!ideas) return <LoadingState label="Loading ideas…" />;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Ideas</h1>
          <p className="text-sm text-zinc-500">Trend radar inbox. Drag cards between columns.</p>
        </div>
        <div className="flex items-center gap-2">
          <Select value={pillar} onChange={(event) => setPillar(event.target.value)} aria-label="Pillar filter">
            <option value="">All pillars</option>
            {PILLARS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </Select>
          <Button onClick={() => void scanNow()}>Scan now</Button>
        </div>
      </div>

      {ideas.length === 0 ? (
        <EmptyState title="No ideas yet" detail="Run a scan to fill the board from trending sources." />
      ) : (
        <DndContext sensors={sensors} collisionDetection={closestCorners} onDragEnd={(event) => void onDragEnd(event)}>
          <div className="grid gap-3 md:grid-cols-5">
            {COLUMNS.map((column) => (
              <div key={column.id} id={column.id} className="rounded-lg border border-zinc-800 bg-zinc-950/40 p-2">
                <h2 className="mb-2 px-1 text-xs font-medium uppercase tracking-wide text-zinc-400">
                  {column.label}
                </h2>
                <SortableContext items={grouped[column.id].map((idea) => idea.id)} strategy={verticalListSortingStrategy}>
                  <div className="space-y-2" data-column={column.id}>
                    {grouped[column.id].map((idea) => (
                      <IdeaCard key={idea.id} idea={idea} onStart={() => void startProject(idea.id)} />
                    ))}
                  </div>
                </SortableContext>
              </div>
            ))}
          </div>
        </DndContext>
      )}
    </section>
  );
}

function IdeaCard({ idea, onStart }: { idea: Idea; onStart: () => void }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id: idea.id });
  const style = { transform: CSS.Transform.toString(transform), transition };
  const counts = new Map<string, number>();
  for (const source of idea.sources ?? []) {
    counts.set(source.source_type, (counts.get(source.source_type) ?? 0) + 1);
  }
  return (
    <article
      ref={setNodeRef}
      style={style}
      className="rounded-md border border-zinc-800 bg-zinc-900 p-2"
      {...attributes}
      {...listeners}
    >
      <p className="text-sm font-medium text-zinc-100">{idea.title}</p>
      {idea.pillar ? (
        <div className="mt-1">
          <Badge className="border-sky-800 text-sky-300">{idea.pillar}</Badge>
        </div>
      ) : null}
      <ScoreBars score={idea.score ?? {}} />
      <p className="mt-1 font-mono text-[11px] text-zinc-500">
        {[...counts.entries()].map(([kind, count]) => `${kind}:${count}`).join(" · ") || "no sources"}
      </p>
      <div className="mt-2">
        <Button
          variant="ghost"
          onPointerDown={(event) => event.stopPropagation()}
          onClick={onStart}
        >
          Start project
        </Button>
      </div>
    </article>
  );
}

function ScoreBars({ score }: { score: Idea["score"] }) {
  const rows = [
    ["novelty", score.novelty],
    ["fit", score.pillar_fit],
    ["hook", score.hook],
    ["evergreen", score.evergreen],
  ] as const;
  return (
    <div className="mt-2 space-y-1">
      {rows.map(([label, value]) => (
        <div key={label} className="flex items-center gap-2">
          <span className="w-16 font-mono text-[10px] uppercase text-zinc-500">{label}</span>
          <div className="h-1.5 flex-1 rounded bg-zinc-800">
            <div className="h-1.5 rounded bg-sky-500" style={{ width: `${Math.min(100, (Number(value) || 0) * 10)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}
