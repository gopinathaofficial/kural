import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { Button } from "../../components/ui";

type MediaItem = {
  id: string;
  filename: string;
  kind: string;
  duration_s: number | null;
  tags: string[];
  proxy_url: string | null;
  thumb_url: string | null;
  transcript?: { segments?: Array<{ text: string }> } | null;
};

type Clip = { start: number; end: number; title: string; hook: string; score: number };

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) throw new Error(await response.text());
  return (await response.json()) as T;
}

async function uploadFile(file: File, onProgress: (pct: number) => void): Promise<MediaItem> {
  const start = await api<{ upload_id: string; chunk_size: number }>("/media/uploads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename: file.name, size: file.size, mime: file.type || "application/octet-stream" }),
  });
  const chunk = start.chunk_size;
  const total = Math.ceil(file.size / chunk);
  for (let index = 0; index < total; index++) {
    const blob = file.slice(index * chunk, Math.min(file.size, (index + 1) * chunk));
    const response = await fetch(`/api/media/uploads/${start.upload_id}/${index}`, { method: "PUT", body: blob });
    if (!response.ok) throw new Error(await response.text());
    onProgress(Math.round(((index + 1) / total) * 100));
  }
  return api<MediaItem>(`/media/uploads/${start.upload_id}/complete`, { method: "POST" });
}

export function MediaLibrary() {
  const { mediaId } = useParams();
  const [items, setItems] = useState<MediaItem[]>([]);
  const [detail, setDetail] = useState<MediaItem | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  const refresh = useCallback(async () => {
    const list = await api<MediaItem[]>(`/media${query ? `?q=${encodeURIComponent(query)}` : ""}`);
    setItems(Array.isArray(list) ? list : []);
  }, [query]);

  useEffect(() => {
    let cancelled = false;
    api<MediaItem[]>(`/media${query ? `?q=${encodeURIComponent(query)}` : ""}`)
      .then((list) => {
        if (!cancelled) setItems(Array.isArray(list) ? list : []);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "load failed");
      });
    return () => {
      cancelled = true;
    };
  }, [query]);

  useEffect(() => {
    let cancelled = false;
    if (!mediaId) {
      return () => {
        cancelled = true;
      };
    }
    api<MediaItem>(`/media/${mediaId}`)
      .then((item) => {
        if (!cancelled) setDetail(item);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(String(err));
      });
    return () => {
      cancelled = true;
    };
  }, [mediaId]);

  const onFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    setError(null);
    try {
      for (const file of Array.from(files)) {
        setProgress(0);
        await uploadFile(file, setProgress);
      }
      setProgress(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "upload failed");
      setProgress(null);
    }
  };

  if (mediaId && detail && detail.id === mediaId) {
    return (
      <div className="space-y-4 p-4">
        <Link to="/media" className="text-sm text-sky-400">Back to library</Link>
        <h1 className="text-lg font-semibold">{detail.filename}</h1>
        {detail.proxy_url ? <video className="max-h-80 rounded" src={detail.proxy_url} controls /> : null}
        <div className="flex flex-wrap gap-2">
          {(detail.tags ?? []).map((tag) => (
            <span key={tag} className="rounded bg-zinc-800 px-2 py-0.5 text-xs">{tag}</span>
          ))}
        </div>
        <p className="text-sm text-zinc-400">
          {(detail.transcript?.segments ?? []).map((segment) => segment.text).join(" ")}
        </p>
        <div className="flex gap-2">
          <Button onClick={() => void api<{ clips: Clip[] }>(`/media/${detail.id}/clips`, { method: "POST" }).then((payload) => setClips(payload.clips))}>
            Find shorts
          </Button>
          <Link to={`/autoedit/${detail.id}`} className="rounded bg-sky-500 px-3 py-1.5 text-sm text-zinc-950">Auto-edit</Link>
        </div>
        <ul className="space-y-2">
          {clips.map((clip, index) => (
            <li key={`${clip.start}-${index}`} className="rounded border border-zinc-800 p-3">
              <p className="font-medium">{clip.title}</p>
              <p className="text-xs text-zinc-500">{clip.start.toFixed(1)}–{clip.end.toFixed(1)}s · {clip.hook}</p>
              {detail.proxy_url ? (
                <video className="mt-2 max-h-40" src={`${detail.proxy_url}#t=${clip.start},${clip.end}`} controls />
              ) : null}
              <Button
                className="mt-2"
                onClick={() =>
                  void api<{ id: string }>(`/media/${detail.id}/clips/${index}/edit`, { method: "POST" }).then((edit) => {
                    window.location.href = `/autoedit/edit/${edit.id}`;
                  })
                }
              >
                Create edit
              </Button>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div className="space-y-4 p-4">
      <h1 className="text-lg font-semibold">Media</h1>
      <div
        className="rounded-lg border border-dashed border-zinc-700 p-8 text-center"
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          void onFiles(event.dataTransfer.files);
        }}
      >
        <p className="text-sm text-zinc-400">Drop video, audio, or images here</p>
        <input className="mt-3 text-sm" type="file" multiple onChange={(event) => void onFiles(event.target.files)} />
        {progress !== null ? <p className="mt-2 text-xs text-sky-400">Uploading {progress}%</p> : null}
      </div>
      <input
        className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm"
        placeholder="Search filename, tags, transcript"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      {error ? <p className="text-sm text-red-400">{error}</p> : null}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {items.map((item) => (
          <Link key={item.id} to={`/media/${item.id}`} className="rounded border border-zinc-800 bg-zinc-950 p-2">
            {item.proxy_url ? (
              <video className="h-28 w-full rounded object-cover" src={item.proxy_url} muted onMouseEnter={(e) => void e.currentTarget.play()} onMouseLeave={(e) => e.currentTarget.pause()} />
            ) : (
              <div className="flex h-28 items-center justify-center bg-zinc-900 text-xs text-zinc-500">{item.kind}</div>
            )}
            <p className="mt-2 truncate text-sm">{item.filename}</p>
            <div className="mt-1 flex flex-wrap gap-1">
              {(item.tags ?? []).map((tag) => (
                <span key={tag} className="rounded bg-zinc-800 px-1.5 text-[10px]">{tag}</span>
              ))}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
