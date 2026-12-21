import { DndContext, PointerSensor, closestCenter, useSensor, useSensors } from "@dnd-kit/core";
import { SortableContext, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { PATTERNS, type TimelineT } from "@kural/templates";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { studio } from "../../api/studio";
import { Icon } from "../../components/Icon";
import { AsyncPanel } from "../../components/Studio";
import { formatStatus, wordCount } from "../../lib/format";
import { SchemaForm } from "./SchemaForm";
import { ShotList } from "./ShotList";
import { blankScene, sceneStyleSchema } from "./sceneShape";
import type { Scene, useReel } from "./useReel";

function SceneRow({ scene, index, selected, select, seconds }: {
  scene: Scene; index: number; selected: boolean; select: (id: string) => void; seconds: number;
}) {
  const { setNodeRef, listeners, transform, transition } = useSortable({ id: scene.id });
  return <button ref={setNodeRef} {...listeners} className="scene-row" aria-pressed={selected}
    aria-description={`Select scene ${index + 1} · ${scene.type}`} onClick={() => select(scene.id)}
    style={{ transform: CSS.Transform.toString(transform), transition }}>
    <span className="meta">{String(index + 1).padStart(2, "0")}</span>
    <span>{formatStatus(scene.id)}</span>
    <span className="meta">{seconds.toFixed(1)}s</span>
  </button>;
}

type ToolsProps = {
  reel: ReturnType<typeof useReel>; index: number; timeline: TimelineT; select: (id: string) => void;
  reorder: (from: number, to: number) => void;
};

export function SceneTools({ reel, index, timeline, select, reorder }: ToolsProps) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));
  const { scenes } = reel.doc;
  const ids = scenes.map(scene => scene.id);
  const scene = scenes[index];
  function add(type: string) {
    if (!type) return;
    if (scenes.length >= 10) {
      window.alert("A reel can have at most 10 scenes.");
      return;
    }
    const id = `${type === "duplicate" ? scene.type : type}-${crypto.randomUUID().slice(0, 6)}`;
    const next: Scene = type === "duplicate" ? { ...scene, id } : blankScene(type, id);
    const items = [...scenes];
    items.splice(index + 1, 0, next);
    reel.edit({ ...reel.doc, scenes: items });
    select(id);
  }
  return <div className="scene-tools studio-stack">
    <h2>Scenes</h2>
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={({ active, over }) => {
      if (over) reorder(ids.indexOf(String(active.id)), ids.indexOf(String(over.id)));
    }}>
      <SortableContext items={ids} strategy={verticalListSortingStrategy}>
        <div className="scene-list">
          {scenes.map((row, i) => <SceneRow key={row.id} scene={row} index={i} selected={index === i}
            select={select} seconds={timeline.scenes[i].duration} />)}
        </div>
      </SortableContext>
    </DndContext>
    <div className="action-row">
      <button className="icon-control" title="Move scene up" aria-label="Move scene up" disabled={!index} onClick={() => reorder(index, index - 1)}><Icon name="up" /></button>
      <button className="icon-control" title="Move scene down" aria-label="Move scene down" disabled={index === scenes.length - 1} onClick={() => reorder(index, index + 1)}><Icon name="down" /></button>
      <button className="quiet" disabled={scenes.length === 1} onClick={() => {
        if (!window.confirm(`Delete scene ${index + 1}?`)) return;
        const items = scenes.filter(item => item.id !== scene.id);
        reel.edit({ ...reel.doc, scenes: items });
        select(items[Math.min(items.length - 1, index)].id);
      }}>Delete</button>
    </div>
    <label>Add scene<select value="" onChange={event => add(event.target.value)}>
      <option value="">Choose pattern</option>
      <option value="duplicate">Duplicate selected</option>
      {Object.keys(PATTERNS).map(type => <option key={type}>{type}</option>)}
    </select></label>
  </div>;
}

export function Inspector({ reel, index, audio = false }: Pick<ToolsProps, "reel" | "index"> & { audio?: boolean }) {
  const [tab, setTab] = useState(audio ? "Audio" : "Script");
  const { doc } = reel;
  const scene = doc.scenes[index];
  const update = (patch: Partial<Scene>) => reel.edit({
    ...doc, scenes: doc.scenes.map(row => row.id === scene.id ? { ...row, ...patch } : row),
  });
  const meta = (patch: Record<string, unknown>) => reel.edit({ ...doc, meta: { ...doc.meta, ...patch } });
  const narration = scene.narration ?? "";
  const properties = sceneStyleSchema(scene);
  return <div className="inspector studio-stack">
    <h2>Scene {index + 1} · {formatStatus(scene.id)}</h2>
    <div className="action-row">
      {["Script", "Style", "Shots", "Audio"].map(name => <button className="tool-tab" key={name} aria-pressed={tab === name}
        onClick={() => setTab(name)}>{name}</button>)}
    </div>
    {tab === "Script" && <>
      <label>Narration<textarea rows={5} value={narration} onChange={e => update({ narration: e.target.value })} /></label>
      <p className="meta">{wordCount(narration)} words · ~{(wordCount(narration) / 2.6).toFixed(1)} s</p>
      <div className="action-row">
        {["pause", "emph"].map(tag => <button key={tag} className="control" onClick={() => update({
          narration: `${narration} [${tag}]`.trim(),
        })}>[{tag}]</button>)}
      </div>
      <label>Caption<input value={String(scene.caption ?? "")} onChange={e => update({ caption: e.target.value })} /></label>
      <label>{narration ? "Pause after scene (seconds)" : "Duration (seconds)"}
        <input type="number" step={0.1} min={narration ? 0 : 0.1} value={narration ? scene.tail_s ?? 0.5 : scene.duration ?? 4}
          onChange={e => update(narration ? { tail_s: Math.max(0, Number(e.target.value)) } : { duration: Math.max(0.1, Number(e.target.value)) })} />
      </label>
      {!reel.saved.asset && <Regenerate reel={reel} scene={scene} />}
    </>}
    {tab === "Style" && <>
      <label>Theme<select value={String(doc.meta.theme ?? "light")} onChange={e => meta({ theme: e.target.value })}>
        <option value="light">Light</option><option value="dark">Dark</option>
      </select></label>
      <p>Pattern · {scene.type}</p>
      <SchemaForm schema={{ properties }} value={scene} onChange={update} />
      <Link className="quiet" to="/brand">Manage caption presets</Link>
    </>}
    {tab === "Shots" && <ShotList reel={reel} scene={scene} />}
    {tab === "Audio" && <>
      <Voice key={JSON.stringify([scene.id, narration, scene.emotion, doc.meta.voice])}
        scene={scene} voice={String(doc.meta.voice ?? "")} change={voice => meta({ voice })}
        emotion={emotion => update({ emotion })} />
      {reel.saved.asset && <label>Music preference<select value={String(doc.meta.music ?? "")} onChange={e => meta({ music: e.target.value })}>
        <option value="">None</option>
        {Array.from(new Set(["calm", "focus", "upbeat", String(doc.meta.music ?? "")])).filter(Boolean).map(value =>
          <option key={value}>{value}</option>)}
      </select></label>}
      <p className="meta">Timing is estimated. The draft preview has no synthesized mix.</p>
    </>}
  </div>;
}

function Voice({ scene, voice, change, emotion }: {
  scene: Scene; voice: string; change: (value: string) => void; emotion: (value: string) => void;
}) {
  const profiles = useQuery(studio.profiles);
  const selected = profiles.data?.find(profile => profile.id === voice);
  const audition = useMutation({ mutationFn: () => studio.audition(voice, scene.narration ?? "", scene.emotion ?? "neutral") });
  return <>
    <AsyncPanel query={profiles} name="voices">
      <label>Voice<select value={voice} onChange={e => { audition.reset(); change(e.target.value); }}>
        {!selected && <option value={voice}>{voice || "Choose a profile"}</option>}
        {profiles.data?.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
      </select></label>
    </AsyncPanel>
    <label>Emotion<select value={scene.emotion ?? "neutral"} onChange={e => { audition.reset(); emotion(e.target.value); }}>
      {["neutral", "excited", "curious", "serious", "playful", "emphatic"].map(value => <option key={value}>{value}</option>)}
    </select></label>
    {selected && scene.narration ? <button className="control" disabled={audition.isPending} onClick={() => audition.mutate()}>
      {audition.isPending ? "Synthesizing…" : "Audition"}
    </button> : <p className="meta">Audition needs narration and a <Link className="quiet" to="/voice">local voice profile</Link>.</p>}
    {audition.data?.url && <audio controls autoPlay className="w-full" src={audition.data.url} />}
    {audition.error && <p role="alert" className="failure">{audition.error.message}</p>}
  </>;
}

function Regenerate({ reel, scene }: Pick<ToolsProps, "reel"> & { scene: Scene }) {
  const mutation = useMutation({
    mutationFn: (instruction: string) => reel.regenerate(scene.id, instruction),
  });
  return <>
    <button className="quiet" disabled={reel.dirty || mutation.isPending} onClick={() => {
      const instruction = window.prompt("Rewrite only this saved scene. What should change?");
      if (instruction?.trim()) mutation.mutate(instruction);
    }}>Regenerate this scene</button>
    {reel.dirty && <p className="meta">Save before regenerating.</p>}
    {mutation.error && <p role="alert" className="failure">{mutation.error.message}</p>}
  </>;
}
