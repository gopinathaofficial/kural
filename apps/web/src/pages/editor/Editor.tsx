import { Player, type PlayerRef } from "@remotion/player";
import { DndContext, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { SortableContext, arrayMove, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Reel, buildPreviewTimeline, type TimelineT } from "@kural/templates";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router";
import { Button } from "../../components/ui";
import { api } from "./api";
import { SchemaForm } from "./SchemaForm";

type Scene = Record<string, unknown> & { id: string; type: string; narration?: string; tail_s?: number; duration?: number; emotion?: string };
type ReelDoc = { meta: Record<string, unknown>; scenes: Scene[] };

const EMOTIONS = ["neutral", "happy", "serious", "excited", "calm"];

function SortableScene({
  scene,
  selected,
  onSelect,
}: {
  scene: Scene;
  selected: boolean;
  onSelect: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id: scene.id });
  return (
    <button
      ref={setNodeRef}
      type="button"
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`flex w-full items-center justify-between rounded border px-2 py-1 text-left text-sm ${
        selected ? "border-sky-400 bg-zinc-800" : "border-zinc-800 bg-zinc-950"
      }`}
      onClick={onSelect}
      {...attributes}
      {...listeners}
    >
      <span>{scene.id}</span>
      <span className="text-xs text-zinc-500">{scene.type}</span>
    </button>
  );
}

export function Editor() {
  const { assetId, scriptId } = useParams();
  const player = useRef<PlayerRef>(null);
  const [doc, setDoc] = useState<ReelDoc | null>(null);
  const [scriptKey, setScriptKey] = useState<string | null>(scriptId ?? null);
  const [selected, setSelected] = useState<string | null>(null);
  const [schema, setSchema] = useState<Record<string, unknown> | null>(null);
  const [patterns, setPatterns] = useState<Array<{ type: string; purpose?: string }>>([]);
  const [captionStyle, setCaptionStyle] = useState("karaoke");
  const [music, setMusic] = useState("calm");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 4 } }));

  const load = useCallback(async () => {
    try {
      if (scriptId) {
        const payload = await api<{ id: string; reel_doc: ReelDoc }>(`/scripts/${scriptId}`);
        setDoc(payload.reel_doc);
        setScriptKey(payload.id);
        setSelected(payload.reel_doc.scenes[0]?.id ?? null);
        setError(null);
        return;
      }
      if (assetId) {
        try {
          const asset = await api<{ doc?: ReelDoc; reel_doc?: ReelDoc }>(`/assets/${assetId}`);
          const next = asset.doc ?? asset.reel_doc;
          if (next) {
            setDoc(next);
            setSelected(next.scenes[0]?.id ?? null);
            setError(null);
            return;
          }
        } catch {
          /* assets workstream may still be a stub */
        }
        const payload = await api<{ id: string; reel_doc: ReelDoc }>(`/scripts/${assetId}`);
        setDoc(payload.reel_doc);
        setScriptKey(payload.id);
        setSelected(payload.reel_doc.scenes[0]?.id ?? null);
        setError(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load editor");
    }
  }, [assetId, scriptId]);

  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      if (cancelled) return;
      await load();
    };
    void run();
    void api<{ patterns: Array<{ type: string; purpose?: string }> }>("/patterns")
      .then((payload) => {
        if (!cancelled) setPatterns(payload.patterns ?? []);
      })
      .catch(() => {
        if (!cancelled) setPatterns([]);
      });
    void fetch("/schema/reel.schema.json")
      .then((response) => (response.ok ? response.json() : null))
      .then((payload) => {
        if (!cancelled) setSchema(payload as Record<string, unknown> | null);
      })
      .catch(() => {
        if (!cancelled) setSchema(null);
      });
    return () => {
      cancelled = true;
    };
  }, [load]);

  const timeline: TimelineT | null = useMemo(() => (doc ? buildPreviewTimeline(doc) : null), [doc]);
  const scene = doc?.scenes.find((item) => item.id === selected) ?? null;
  const sceneSchema = useMemo(() => {
    if (!schema || !scene) return null;
    const defs = (schema.$defs ?? {}) as Record<string, { properties?: Record<string, unknown> }>;
    const key = `${scene.type[0]?.toUpperCase() ?? ""}${scene.type.slice(1)}Scene`;
    const alt = Object.keys(defs).find((name) => name.toLowerCase().startsWith(scene.type.toLowerCase()));
    return (defs[key] ?? (alt ? defs[alt] : null)) as { properties?: Record<string, never> } | null;
  }, [schema, scene]);

  const save = useCallback(async () => {
    if (!doc) return;
    setStatus("Saving…");
    try {
      if (scriptKey) {
        await api(`/scripts/${scriptKey}`, { method: "PUT", body: JSON.stringify(doc) });
      } else if (assetId) {
        await api(`/assets/${assetId}/versions`, { method: "PUT", body: JSON.stringify({ doc }) });
      }
      setStatus("Saved");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    }
  }, [assetId, doc, scriptKey]);

  const render = async () => {
    if (!scriptKey) return;
    await save();
    await api(`/scripts/${scriptKey}/render`, { method: "POST" });
    setStatus("Render queued");
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) {
        if (!(event.ctrlKey && event.key.toLowerCase() === "s")) return;
      }
      if (event.code === "Space") {
        event.preventDefault();
        const node = player.current;
        if (!node) return;
        if (node.isPlaying()) node.pause();
        else node.play();
      }
      if (event.key === "j") player.current?.seekTo(Math.max(0, (player.current.getCurrentFrame() ?? 0) - 30));
      if (event.key === "k") player.current?.pause();
      if (event.key === "l") player.current?.seekTo((player.current.getCurrentFrame() ?? 0) + 30);
      if (event.ctrlKey && event.key.toLowerCase() === "s") {
        event.preventDefault();
        void save();
      }
      if (event.key === "Delete" && selected && doc) {
        if (window.confirm(`Delete scene ${selected}?`)) {
          const scenes = doc.scenes.filter((item) => item.id !== selected);
          setDoc({ ...doc, scenes });
          setSelected(scenes[0]?.id ?? null);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [doc, save, selected]);

  const onDragEnd = (event: DragEndEvent) => {
    if (!doc || !event.over || event.active.id === event.over.id) return;
    const oldIndex = doc.scenes.findIndex((item) => item.id === event.active.id);
    const newIndex = doc.scenes.findIndex((item) => item.id === event.over?.id);
    setDoc({ ...doc, scenes: arrayMove(doc.scenes, oldIndex, newIndex) });
  };

  if (!assetId && !scriptId) {
    return (
      <div className="space-y-3 p-4">
        <h1 className="text-lg font-semibold">Editor</h1>
        <p className="text-sm text-zinc-400">Open a run and use its script id at /editor/script/&lt;id&gt;.</p>
      </div>
    );
  }

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-3 p-3">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-lg font-semibold">Editor</h1>
        <div className="flex items-center gap-2">
          <select className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm" value={captionStyle} onChange={(e) => setCaptionStyle(e.target.value)}>
            <option value="karaoke">karaoke</option>
            <option value="bold_pop">bold_pop</option>
            <option value="minimal">minimal</option>
          </select>
          <select className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm" value={music} onChange={(e) => setMusic(e.target.value)}>
            <option value="calm">calm</option>
            <option value="focus">focus</option>
            <option value="upbeat">upbeat</option>
          </select>
          <Button variant="ghost" onClick={() => void save()}>Save</Button>
          <Button onClick={() => void render()}>Render</Button>
        </div>
      </div>
      {error ? <p className="text-sm text-red-400">{error}</p> : null}
      {status ? <p className="text-xs text-zinc-500">{status}</p> : null}

      <div className="flex justify-center rounded-lg border border-zinc-800 bg-black p-2">
        {timeline ? (
          <Player
            ref={player}
            component={Reel}
            inputProps={{ timeline }}
            durationInFrames={timeline.totalFrames}
            compositionWidth={1080}
            compositionHeight={1920}
            fps={30}
            style={{ width: 270, height: 480 }}
            controls
          />
        ) : (
          <p className="p-8 text-sm text-zinc-500">Loading timeline…</p>
        )}
      </div>

      {timeline ? (
        <div className="space-y-1 text-xs">
          {(["scenes", "voice", "captions", "music", "overlays"] as const).map((lane) => (
            <div key={lane} className="flex items-center gap-2">
              <span className="w-16 uppercase text-zinc-500">{lane}</span>
              <div className="flex h-7 flex-1 overflow-hidden rounded bg-zinc-900">
                {lane === "music" ? (
                  <div className="h-full w-full bg-emerald-900/60" title="music volume">
                    <input type="range" min={0} max={1} step={0.05} defaultValue={0.24} className="w-full" />
                  </div>
                ) : (
                  timeline.scenes.map((item) => (
                    <button
                      key={`${lane}-${item.id}`}
                      type="button"
                      className={`h-full border-r border-zinc-800 ${selected === item.id ? "bg-sky-700" : "bg-zinc-800"}`}
                      style={{ width: `${(item.duration / timeline.totalSeconds) * 100}%` }}
                      onClick={() => setSelected(item.id)}
                      onMouseUp={(event) => {
                        if (!doc || !scene || scene.id !== item.id) return;
                        const rect = (event.currentTarget as HTMLButtonElement).getBoundingClientRect();
                        const ratio = (event.clientX - rect.left) / rect.width;
                        if (ratio < 0.85) return;
                        const next = { ...doc };
                        next.scenes = doc.scenes.map((sc) => {
                          if (sc.id !== item.id) return sc;
                          if (sc.narration) return { ...sc, tail_s: Math.max(0.1, (sc.tail_s ?? 0.5) + 0.1) };
                          return { ...sc, duration: Math.max(1, (sc.duration ?? 4) + 0.25) };
                        });
                        setDoc(next);
                      }}
                    />
                  ))
                )}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="grid min-h-0 flex-1 grid-cols-2 gap-3">
        <div className="space-y-2 overflow-auto rounded border border-zinc-800 p-2">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium">Scenes</p>
            <select
              className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-xs"
              defaultValue=""
              onChange={(event) => {
                if (!doc || !event.target.value) return;
                const id = `${event.target.value}-${doc.scenes.length + 1}`;
                const next: Scene = { id, type: event.target.value, narration: "", tail_s: 0.5 };
                setDoc({ ...doc, scenes: [...doc.scenes, next] });
                setSelected(id);
                event.target.value = "";
              }}
            >
              <option value="">Add scene</option>
              {patterns.map((pattern) => (
                <option key={pattern.type} value={pattern.type}>
                  {pattern.type}
                </option>
              ))}
            </select>
          </div>
          {doc ? (
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
              <SortableContext items={doc.scenes.map((item) => item.id)} strategy={verticalListSortingStrategy}>
                <div className="space-y-1">
                  {doc.scenes.map((item) => (
                    <SortableScene key={item.id} scene={item} selected={item.id === selected} onSelect={() => setSelected(item.id)} />
                  ))}
                </div>
              </SortableContext>
            </DndContext>
          ) : null}
        </div>
        <div className="space-y-2 overflow-auto rounded border border-zinc-800 p-2">
          {scene && doc ? (
            <>
              <label className="block text-xs text-zinc-400">
                Narration
                <textarea
                  className="mt-1 min-h-24 w-full rounded border border-zinc-700 bg-zinc-900 p-2 text-sm"
                  value={scene.narration ?? ""}
                  onChange={(event) =>
                    setDoc({
                      ...doc,
                      scenes: doc.scenes.map((item) => (item.id === scene.id ? { ...item, narration: event.target.value } : item)),
                    })
                  }
                />
              </label>
              <div className="flex gap-2">
                <select
                  className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm"
                  value={scene.emotion ?? "neutral"}
                  onChange={(event) =>
                    setDoc({
                      ...doc,
                      scenes: doc.scenes.map((item) => (item.id === scene.id ? { ...item, emotion: event.target.value } : item)),
                    })
                  }
                >
                  {EMOTIONS.map((emotion) => (
                    <option key={emotion}>{emotion}</option>
                  ))}
                </select>
                <Button variant="ghost" onClick={() => {
                  const narration = `${scene.narration ?? ""} [pause]`.trim();
                  setDoc({ ...doc, scenes: doc.scenes.map((item) => (item.id === scene.id ? { ...item, narration } : item)) });
                }}>[pause]</Button>
                <Button variant="ghost" onClick={() => {
                  const narration = `${scene.narration ?? ""} [emph]`.trim();
                  setDoc({ ...doc, scenes: doc.scenes.map((item) => (item.id === scene.id ? { ...item, narration } : item)) });
                }}>[emph]</Button>
              </div>
              <p className="text-xs text-zinc-500">
                {(scene.narration ?? "").split(/\s+/).filter(Boolean).length} words
                {" · "}
                budget ~{Math.round(((scene.narration ?? "").split(/\s+/).filter(Boolean).length / 2.6) * 10) / 10}s
              </p>
              <SchemaForm
                schema={sceneSchema}
                value={scene}
                onChange={(next) =>
                  setDoc({
                    ...doc,
                    scenes: doc.scenes.map((item) => (item.id === scene.id ? ({ ...item, ...next } as Scene) : item)),
                  })
                }
              />
              <div className="flex gap-2">
                <Button
                  variant="ghost"
                  onClick={() => {
                    const instruction = window.prompt("Regenerate instruction", "Make it clearer") ?? "";
                    if (!scriptKey) return;
                    void api(`/scripts/${scriptKey}/scenes/${scene.id}/regenerate`, {
                      method: "POST",
                      body: JSON.stringify({ instruction }),
                    }).then(() => load());
                  }}
                >
                  Regenerate
                </Button>
                <Button
                  variant="ghost"
                  onClick={() => {
                    void api("/voice/preview", {
                      method: "POST",
                      body: JSON.stringify({ text: scene.narration, emotion: scene.emotion ?? "neutral" }),
                    }).catch((err: unknown) => setError(err instanceof Error ? err.message : "Preview unavailable"));
                  }}
                >
                  Preview voice
                </Button>
              </div>
            </>
          ) : (
            <p className="text-sm text-zinc-500">Select a scene</p>
          )}
        </div>
      </div>
    </div>
  );
}
