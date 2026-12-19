import { Player } from "@remotion/player";
import { DEFAULT_BRAND, Footage, footageDurationFrames, outputSize, remapWords, type FootageEdl } from "@kural/templates";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router";
import { Button } from "../../components/ui";

type Word = { w: string; start: number; end: number; removed?: boolean; reason?: string | null };
type EditOut = {
  id: string;
  media_id: string;
  edl: FootageEdl;
  crop_plan?: { keys?: Array<{ t: number; cx: number; cy: number; scale: number }> } | null;
  proxy_url: string;
  stats: { original_s: number; edited_s: number; removed: Record<string, number> };
};

const REASON_COLOR: Record<string, string> = {
  silence: "text-zinc-500",
  filler: "text-amber-400",
  retake: "text-fuchsia-400",
  user: "text-red-400",
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers },
  });
  if (!response.ok) throw new Error(await response.text());
  return (await response.json()) as T;
}

export function AutoEdit() {
  const { mediaId, editId } = useParams();
  const [mediaList, setMediaList] = useState<Array<{ id: string; filename: string }>>([]);
  const [edit, setEdit] = useState<EditOut | null>(null);
  const [undo, setUndo] = useState<FootageEdl[]>([]);
  const [selection, setSelection] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [output, setOutput] = useState<"9x16" | "16x9" | "1x1">("9x16");

  useEffect(() => {
    let cancelled = false;
    api<Array<{ id: string; filename: string }>>("/media")
      .then((list) => {
        if (!cancelled) setMediaList(list);
      })
      .catch(() => {
        if (!cancelled) setMediaList([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (!editId) return undefined;
    api<EditOut>(`/edits/${editId}`)
      .then((payload) => {
        if (cancelled) return;
        setEdit(payload);
        setOutput(payload.edl.output);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(String(err));
      });
    return () => {
      cancelled = true;
    };
  }, [editId]);

  const start = async (id: string) => {
    try {
      const payload = await api<EditOut>("/edits", { method: "POST", body: JSON.stringify({ media_id: id, output }) });
      setEdit(payload);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build edit");
    }
  };

  useEffect(() => {
    let cancelled = false;
    if (!mediaId || mediaId === "edit" || editId) return undefined;
    api<EditOut>("/edits", { method: "POST", body: JSON.stringify({ media_id: mediaId, output: "9x16" }) })
      .then((payload) => {
        if (!cancelled) setEdit(payload);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not build edit");
      });
    return () => {
      cancelled = true;
    };
  }, [mediaId, editId]);

  const patchWords = async (words: Word[]) => {
    if (!edit) return;
    setUndo((stack) => [...stack, edit.edl]);
    const payload = await api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ words }) });
    setEdit(payload);
  };

  const toggle = (index: number, shift: boolean) => {
    if (!edit) return;
    if (shift && selection.length) {
      const from = Math.min(selection[0], index);
      const to = Math.max(selection[0], index);
      setSelection(Array.from({ length: to - from + 1 }, (_, i) => from + i));
      return;
    }
    const words = edit.edl.words.map((word, i) =>
      i === index ? { ...word, removed: !word.removed, reason: !word.removed ? "user" : null } : word,
    );
    void patchWords(words);
    setSelection([index]);
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!edit) return;
      if (event.key === "Delete" && selection.length) {
        const words = edit.edl.words.map((word, i) => (selection.includes(i) ? { ...word, removed: true, reason: "user" } : word));
        void patchWords(words);
      }
      if (event.ctrlKey && event.key.toLowerCase() === "z") {
        const prev = undo[undo.length - 1];
        if (!prev) return;
        setUndo((stack) => stack.slice(0, -1));
        void api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ words: prev.words }) }).then(setEdit);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const wordsOut = useMemo(() => (edit ? remapWords(edit.edl) : []), [edit]);
  const size = outputSize(edit?.edl.output ?? output);
  const frames = edit ? footageDurationFrames(edit.edl, 30) : 30;

  if (!edit) {
    return (
      <div className="space-y-3 p-4">
        <h1 className="text-lg font-semibold">Auto-Edit</h1>
        <p className="text-sm text-zinc-400">Choose a media item to build an EDL.</p>
        {error ? <p className="text-sm text-red-400">{error}</p> : null}
        <ul className="space-y-1">
          {mediaList.map((item) => (
            <li key={item.id}>
              <button type="button" className="text-sky-400" onClick={() => void start(item.id)}>
                {item.filename}
              </button>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div className="grid h-[calc(100vh-4rem)] grid-cols-2 gap-3 p-3">
      <div className="overflow-auto rounded border border-zinc-800 p-3">
        <h1 className="mb-2 text-lg font-semibold">Transcript</h1>
        <p className="mb-3 text-xs text-zinc-500">
          {edit.stats.original_s.toFixed(1)}s → {edit.stats.edited_s.toFixed(1)}s · silence {edit.stats.removed.silence} · filler{" "}
          {edit.stats.removed.filler} · retake {edit.stats.removed.retake} · user {edit.stats.removed.user}
        </p>
        <p className="leading-8">
          {edit.edl.words.map((word, index) => {
            const gap = index > 0 ? word.start - edit.edl.words[index - 1].end : 0;
            return (
              <span key={`${word.start}-${index}`}>
                {gap >= 0.45 ? <span className="mx-1 rounded bg-zinc-800 px-1 text-[10px] text-zinc-400">[{gap.toFixed(1)}s]</span> : null}
                <button
                  type="button"
                  className={`mx-0.5 ${word.removed ? `line-through ${REASON_COLOR[word.reason ?? "user"]}` : "text-zinc-100"} ${
                    selection.includes(index) ? "bg-sky-900" : ""
                  }`}
                  onClick={(event) => toggle(index, event.shiftKey)}
                >
                  {word.w}
                </button>
              </span>
            );
          })}
        </p>
      </div>
      <div className="space-y-3 overflow-auto rounded border border-zinc-800 p-3">
        <Player
          component={Footage}
          inputProps={{
            src: edit.proxy_url,
            edl: edit.edl,
            crop: edit.crop_plan?.keys ?? [],
            brand: DEFAULT_BRAND,
            words: wordsOut,
          }}
          durationInFrames={frames}
          compositionWidth={size.width}
          compositionHeight={size.height}
          fps={30}
          style={{ width: "100%", maxHeight: 420 }}
          controls
        />
        <div className="flex flex-wrap gap-2">
          <select
            className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm"
            value={edit.edl.output}
            onChange={(event) => {
              const next = event.target.value as "9x16" | "16x9" | "1x1";
              void api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ output: next }) }).then(setEdit);
            }}
          >
            <option value="9x16">9:16</option>
            <option value="16x9">16:9</option>
            <option value="1x1">1:1</option>
          </select>
          {(["captions", "intro", "outro", "punch_ins"] as const).map((flag) => (
            <label key={flag} className="flex items-center gap-1 text-sm">
              <input
                type="checkbox"
                checked={Boolean((edit.edl as Record<string, unknown>)[flag] ?? true)}
                onChange={(event) =>
                  void api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ [flag]: event.target.checked }) }).then(setEdit)
                }
              />
              {flag}
            </label>
          ))}
          <Button onClick={() => void api(`/edits/${edit.id}/render`, { method: "POST" })}>Render</Button>
        </div>
        <div>
          <p className="text-sm font-medium">Overlays</p>
          <ul className="mt-1 space-y-1 text-sm">
            {(edit.edl.segments[0]?.overlays ?? []).map((overlay, index) => (
              <li key={index} className="flex items-center justify-between rounded bg-zinc-900 px-2 py-1">
                <span>
                  {overlay.kind} {overlay.start.toFixed(1)}–{overlay.end.toFixed(1)} {overlay.text ?? ""}
                </span>
                <button
                  type="button"
                  className="text-xs text-red-400"
                  onClick={() => {
                    const overlays = (edit.edl.segments[0]?.overlays ?? []).filter((_, i) => i !== index);
                    void api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ overlays }) }).then(setEdit);
                  }}
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
          <Button
            className="mt-2"
            variant="ghost"
            onClick={() => {
              const overlays = [
                ...(edit.edl.segments[0]?.overlays ?? []),
                { kind: "pattern", start: 0, end: 3, scene: { id: "kp", type: "keypoint", narration: "Key point", term: "Note", definition: "Added overlay" } },
              ];
              void api<EditOut>(`/edits/${edit.id}`, { method: "PATCH", body: JSON.stringify({ overlays }) }).then(setEdit);
            }}
          >
            Add pattern overlay
          </Button>
        </div>
        {error ? <p className="text-sm text-red-400">{error}</p> : null}
      </div>
    </div>
  );
}
