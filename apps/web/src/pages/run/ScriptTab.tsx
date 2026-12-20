import { useMemo, useState } from "react";
import { getClient } from "../../api/client";
import { scriptToDoc } from "../../api/normalize";
import type { RunDetail, Scene, Script } from "../../api/types";
import { Button, EmptyState, Field, Input, Textarea } from "../../components/ui";
import { wordCount } from "../../lib/format";

export function ScriptTab({ run, onChanged }: { run: RunDetail; onChanged: () => Promise<void> }) {
  const script = run.script;
  if (!script) {
    return <EmptyState title="No script yet" detail="Scenes appear after the writer and critic finish." />;
  }
  return <ScriptEditor key={script.id} run={run} script={script} onChanged={onChanged} />;
}

function ScriptEditor({
  run,
  script,
  onChanged,
}: {
  run: RunDetail;
  script: Script;
  onChanged: () => Promise<void>;
}) {
  const [scenes, setScenes] = useState<Scene[]>(script.scenes);
  const [meta, setMeta] = useState(script.meta);
  const [selectedId, setSelectedId] = useState(script.scenes[0]?.id ?? "");
  const [propsText, setPropsText] = useState(() => JSON.stringify(script.scenes[0]?.props ?? {}, null, 2));
  const [propsError, setPropsError] = useState<string | null>(null);
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const [seenScript, setSeenScript] = useState(script);

  if (!dirty && script !== seenScript) {
    setSeenScript(script);
    setScenes(script.scenes);
    setMeta(script.meta);
    const current = script.scenes.find((scene) => scene.id === selectedId) ?? script.scenes[0];
    if (current) {
      setSelectedId(current.id);
      setPropsText(JSON.stringify(current.props, null, 2));
    }
  }

  const selectScene = (scene: Scene) => {
    setSelectedId(scene.id);
    setPropsText(JSON.stringify(scene.props, null, 2));
    setPropsError(null);
  };

  const selected = scenes.find((scene) => scene.id === selectedId) ?? scenes[0] ?? null;
  const targetSeconds = run.brief.targetSeconds ?? 45;
  const budget = targetSeconds * 2.6;
  const words = useMemo(() => scenes.reduce((sum, scene) => sum + wordCount(scene.narration), 0), [scenes]);
  const low = budget * 0.9;
  const high = budget * 1.1;
  const inBudget = words >= low && words <= high;

  const updateSelected = (patch: Partial<Scene>) => {
    if (!selected) return;
    setDirty(true);
    setScenes((prev) => prev.map((scene) => (scene.id === selected.id ? { ...scene, ...patch } : scene)));
  };

  const onPropsChange = (value: string) => {
    setPropsText(value);
    setDirty(true);
    try {
      const parsed = JSON.parse(value) as unknown;
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        setPropsError("Props must be a JSON object.");
        return;
      }
      setPropsError(null);
      updateSelected({ props: parsed as Record<string, unknown> });
    } catch {
      setPropsError("Props JSON is invalid.");
    }
  };

  const save = async () => {
    if (propsError) return;
    setBusy("save");
    setError(null);
    try {
      await getClient().saveScript(script.id, scriptToDoc({ meta, scenes }));
      setDirty(false);
      setNotice("Saved");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(null);
    }
  };

  const regenerate = async () => {
    if (!selected) return;
    setBusy("regen");
    setError(null);
    try {
      const next = await getClient().regenerateScene(script.id, selected.id, instruction);
      setScenes(next.scenes);
      setMeta(next.meta);
      const current = next.scenes.find((scene) => scene.id === selected.id) ?? next.scenes[0];
      if (current) setPropsText(JSON.stringify(current.props, null, 2));
      setDirty(false);
      setNotice("Scene regenerated");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regenerate failed");
    } finally {
      setBusy(null);
    }
  };

  const approve = async () => {
    setBusy("approve");
    setError(null);
    try {
      let version = script.version;
      if (dirty) {
        const result = await getClient().saveScript(script.id, scriptToDoc({ meta, scenes }));
        version = result.version;
        setDirty(false);
      }
      await getClient().resume(run.id, "approve", { script_id: script.id, version });
      setNotice("Approved");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approve failed");
    } finally {
      setBusy(null);
    }
  };

  if (scenes.length === 0) {
    return <EmptyState title="Script has no scenes" detail="The reel document did not include a scene list." />;
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
      <aside className="rounded-lg border border-zinc-800">
        <p className="border-b border-zinc-800 px-3 py-2 text-xs uppercase tracking-wide text-zinc-500">Scenes</p>
        <ul>
          {scenes.map((scene, index) => (
            <li key={scene.id}>
              <button
                type="button"
                className={`flex w-full items-center justify-between px-3 py-2 text-left text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-sky-400 ${
                  scene.id === selected?.id ? "bg-zinc-800 text-zinc-50" : "text-zinc-300 hover:bg-zinc-900"
                }`}
                onClick={() => selectScene(scene)}
              >
                <span>
                  {index + 1}. {scene.id}
                </span>
                <span className="font-mono text-[11px] text-zinc-500">{scene.type}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-zinc-800 px-3 py-2">
          <p className={`font-mono text-xs ${inBudget ? "text-emerald-300" : "text-amber-300"}`}>
            {words} / {budget.toFixed(0)} words · budget ±10% ({low.toFixed(0)}–{high.toFixed(0)})
          </p>
          <p className="font-mono text-xs text-zinc-500">
            critic {script.criticAverage == null ? "—" : script.criticAverage.toFixed(1)}
            {script.approved ? " · approved" : ""}
          </p>
        </div>

        {script.criticScores.length > 0 ? (
          <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {script.criticScores.map((item) => (
              <li key={item.name} className="rounded border border-zinc-800 px-2 py-1.5">
                <p className="text-[11px] uppercase tracking-wide text-zinc-500">{item.name.replaceAll("_", " ")}</p>
                <p className="font-mono text-sm text-zinc-100">{item.score.toFixed(1)}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-zinc-500">No critic scores in this payload.</p>
        )}

        {script.criticNotes.length > 0 ? (
          <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-400">
            {script.criticNotes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        ) : null}

        {selected ? (
          <>
            <Field label="Narration" htmlFor="narration">
              <Textarea
                id="narration"
                value={selected.narration}
                onChange={(event) => updateSelected({ narration: event.target.value })}
              />
            </Field>
            <Field label="Caption" htmlFor="caption" hint="Optional on-screen override.">
              <Input
                id="caption"
                value={selected.caption ?? ""}
                onChange={(event) => updateSelected({ caption: event.target.value || null })}
              />
            </Field>
            <Field label="Props JSON" htmlFor="props">
              <Textarea id="props" value={propsText} onChange={(event) => onPropsChange(event.target.value)} />
            </Field>
            {propsError ? <p className="text-sm text-red-400">{propsError}</p> : null}

            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-56 flex-1">
                <Field label="Regenerate instruction" htmlFor="instruction">
                  <Input
                    id="instruction"
                    value={instruction}
                    onChange={(event) => setInstruction(event.target.value)}
                    placeholder="Make the hook more specific"
                  />
                </Field>
              </div>
              <Button variant="ghost" disabled={busy !== null} onClick={() => void regenerate()}>
                {busy === "regen" ? "Regenerating…" : "Regenerate scene"}
              </Button>
            </div>
          </>
        ) : null}

        {error ? <p className="text-sm text-red-400">{error}</p> : null}
        {notice ? (
          <p className="text-sm text-emerald-300" data-testid="script-notice">
            {notice}
          </p>
        ) : null}

        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" disabled={busy !== null || Boolean(propsError)} onClick={() => void save()}>
            {busy === "save" ? "Saving…" : "Save"}
          </Button>
          <Button disabled={busy !== null || script.approved} onClick={() => void approve()}>
            {busy === "approve" ? "Approving…" : "Approve"}
          </Button>
        </div>
      </div>
    </div>
  );
}
