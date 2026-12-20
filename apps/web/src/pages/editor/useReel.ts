import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useBlocker } from "react-router";
import { getClient } from "../../api/client";
import { isRecord } from "../../api/normalize";
import { studio, type Asset } from "../../api/studio";
import { ApiError } from "../../api/types";
import { reelIssues } from "./sceneShape";

export type Scene = Record<string, unknown> & {
  id: string; type: string; narration?: string; duration?: number; tail_s?: number; emotion?: string;
};
export type ReelDoc = { meta: Record<string, unknown>; scenes: Scene[] };
export type SavedReel = { id: string; version: number; doc: ReelDoc; asset?: Asset };

export function reelDoc(raw: Record<string, unknown>): ReelDoc | null {
  if (!isRecord(raw)) return null;
  const doc = isRecord(raw.reel) ? raw.reel : raw;
  if (!Array.isArray(doc.scenes) || !doc.scenes.length || !doc.scenes.every(scene =>
    isRecord(scene) && typeof scene.id === "string" && !!scene.id && typeof scene.type === "string" &&
    (scene.narration == null || typeof scene.narration === "string"))) return null;
  if (new Set(doc.scenes.map(scene => scene.id)).size !== doc.scenes.length) return null;
  return { ...doc, meta: isRecord(doc.meta) ? doc.meta : {}, scenes: doc.scenes };
}

export function useReel(initial: SavedReel) {
  const client = useQueryClient();
  const [saved, setSaved] = useState(initial);
  const [doc, setDoc] = useState(initial.doc);
  const [undo, setUndo] = useState<ReelDoc[]>([]);
  const [redo, setRedo] = useState<ReelDoc[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState<SavedReel | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const lock = useRef(false);
  const dirty = JSON.stringify(doc) !== JSON.stringify(saved.doc);
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    (dirty || saving) && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (!dirty && !saving) return;
    const onClose = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true; };
    window.addEventListener("beforeunload", onClose);
    return () => window.removeEventListener("beforeunload", onClose);
  }, [dirty, saving]);

  function edit(next: ReelDoc) {
    if (lock.current || next === doc) return;
    setUndo(stack => [...stack.slice(-99), doc]);
    setDoc(next);
    setRedo([]);
  }

  function move(back: boolean) {
    if (lock.current) return;
    const stack = back ? undo : redo;
    const next = stack.at(-1);
    if (!next) return;
    (back ? setRedo : setUndo)(items => [...items, doc]);
    (back ? setUndo : setRedo)(stack.slice(0, -1));
    setDoc(next);
  }

  function discard(next: SavedReel) {
    setSaved(next);
    setDoc(next.doc);
    setUndo([]);
    setRedo([]);
    setConflict(null);
    setError("");
  }

  async function current(): Promise<SavedReel> {
    if (!navigator.onLine) throw new Error("Offline. Reconnect to check the saved revision.");
    const { id } = saved;
    const asset = saved.asset ? await client.fetchQuery({ ...studio.asset(id), staleTime: 0 }) : undefined;
    const script = !asset ? await client.fetchQuery({ ...studio.script(id), staleTime: 0 }) : undefined;
    const fresh = reelDoc(asset?.doc ?? script?.reel_doc ?? {});
    if (!fresh || asset?.project_id !== saved.asset?.project_id) throw new Error("The original reel is unavailable.");
    return { id, asset, doc: fresh, version: asset?.current_version ?? script!.version };
  }

  async function save(review = false) {
    if (lock.current || (!dirty && !review)) return;
    lock.current = true;
    setSaving(true);
    setError("");
    try {
      const problems = reelIssues(doc);
      if (problems.length) {
        setError(problems[0] + (problems.length > 1 ? ` (+${problems.length - 1} more)` : ""));
        return;
      }
      // Check before review too, even when the working copy has not changed.
      const fresh = await current();
      if (fresh.version !== saved.version) {
        setConflict(fresh);
        setError("This reel changed in another session.");
        return;
      }
      if (dirty) {
        const { asset, id, version } = fresh;
        let next: SavedReel;
        if (asset) {
          const payload = isRecord(asset.doc.reel) ? { ...asset.doc, reel: doc } : { reel: doc, captions: asset.doc.captions ?? {} };
          const row = await studio.saveVersion(id, payload, version);
          const persisted = reelDoc(row.doc);
          if (!persisted) throw new Error("The response did not include a valid saved reel.");
          const updated = { ...asset, doc: row.doc, current_version: row.version, status: "draft",
            files: [], versions: [...(asset.versions ?? []), row] };
          next = { id, asset: updated, version: row.version, doc: persisted };
          client.setQueryData(studio.asset(id).queryKey, updated);
          for (const key of [["assets"], ["projects"], ["project", asset.project_id]]) void client.invalidateQueries({ queryKey: key });
        } else {
          const result = await studio.saveScript(id, doc);
          const persisted = reelDoc(result.reel_doc);
          if (!persisted || result.id !== id || result.version !== version + 1) throw new Error("Could not confirm the saved script.");
          next = { id, version: result.version, doc: persisted };
          client.setQueryData(studio.script(id).queryKey, result);
          void client.invalidateQueries({ queryKey: ["run"] });
        }
        setSaved(next);
        setDoc(next.doc);
      }
      setReviewing(review);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
      if (err instanceof ApiError && err.status === 409) {
        try { setConflict(await current()); } catch { /* Keep the working copy and inline retry. */ }
      }
    } finally {
      lock.current = false;
      setSaving(false);
    }
  }
  async function regenerate(scene: string, instruction: string) {
    if (dirty || lock.current) return;
    lock.current = true;
    setSaving(true);
    setError("");
    try {
      const fresh = await current();
      if (fresh.version !== saved.version) {
        setConflict(fresh);
        return;
      }
      if (fresh.asset) {
        const part = fresh.doc.scenes.findIndex(item => item.id === scene);
        const queued = await studio.assetAction(fresh.id, "regenerate", {
          instruction, part, expected_version: fresh.version,
        });
        if (!queued.job_id) throw new Error("Regenerate did not return a job.");
        const job = await studio.waitJob(queued.job_id);
        if (job.status !== "done" || job.result?.status !== "proposed") {
          throw new Error(job.error || "Regenerate did not produce a scoped proposal.");
        }
        await studio.decideRegenerate(fresh.id, "accept", {
          job_id: queued.job_id, expected_version: fresh.version,
        });
      } else {
        await getClient().regenerateScene(saved.id, scene, instruction);
      }
      discard(await current());
      void client.invalidateQueries({ queryKey: ["run"] });
      void client.invalidateQueries({ queryKey: ["asset", saved.id] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regenerate failed.");
    } finally {
      lock.current = false;
      setSaving(false);
    }
  }
  return { saved, doc, dirty, saving, error, blocker, conflict, reviewing, setReviewing,
    canUndo: undo.length > 0, canRedo: redo.length > 0, move, edit, save, discard, regenerate,
    keep: () => setConflict(null), current };
}
