import { Thumbnail } from "@remotion/player";
import { Reel, buildDemoTimeline, DEFAULT_BRAND } from "@kural/templates";
import { useEffect, useMemo, useState } from "react";
import { Button, Textarea } from "../../components/ui";

type TemplateRow = {
  id: string;
  kind: string;
  name: string;
  spec: Record<string, unknown>;
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) throw new Error((await response.text()) || `HTTP ${response.status}`);
  return (await response.json()) as T;
}

export function TemplatesGallery() {
  const [rows, setRows] = useState<TemplateRow[]>([]);
  const [openId, setOpenId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const timeline = useMemo(() => buildDemoTimeline(DEFAULT_BRAND), []);

  useEffect(() => {
    api<TemplateRow[]>("/templates")
      .then(setRows)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load templates"));
  }, []);

  const open = rows.find((row) => row.id === openId) ?? null;

  const save = async () => {
    if (!open) return;
    const spec = JSON.parse(draft) as Record<string, unknown>;
    const saved = await api<TemplateRow>(`/templates/${open.id}`, {
      method: "PUT",
      body: JSON.stringify({ name: open.name, spec }),
    });
    setRows((current) => current.map((row) => (row.id === saved.id ? saved : row)));
    setOpenId(null);
  };

  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">Templates</h2>
      {error ? <p className="text-sm text-red-300">{error}</p> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {rows.map((row) => (
          <button
            key={row.id}
            type="button"
            className="rounded-lg border border-zinc-800 bg-zinc-900 p-3 text-left hover:border-zinc-600"
            onClick={() => {
              setOpenId(row.id);
              setDraft(JSON.stringify(row.spec, null, 2));
            }}
          >
            <div className="overflow-hidden rounded-md bg-zinc-950">
              <Thumbnail
                component={Reel}
                inputProps={{ timeline }}
                frameToDisplay={15}
                durationInFrames={timeline.totalFrames}
                fps={timeline.fps}
                compositionWidth={timeline.width}
                compositionHeight={timeline.height}
                style={{ width: "100%", aspectRatio: "9 / 16" }}
              />
            </div>
            <p className="mt-2 text-sm font-medium">{row.name}</p>
            <p className="font-mono text-xs uppercase tracking-wide text-zinc-500">{row.kind}</p>
          </button>
        ))}
      </div>
      {open ? (
        <div className="space-y-2 rounded-lg border border-zinc-800 p-3">
          <p className="text-sm font-medium">{open.name} spec</p>
          <Textarea value={draft} onChange={(event) => setDraft(event.target.value)} />
          <div className="flex gap-2">
            <Button onClick={() => void save()}>Save spec</Button>
            <Button variant="ghost" onClick={() => setOpenId(null)}>
              Close
            </Button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
