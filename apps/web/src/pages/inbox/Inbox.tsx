import { useEffect, useState } from "react";
import { Badge, Button, EmptyState, ErrorState, LoadingState, Textarea } from "../../components/ui";

type Item = {
  id: string;
  platform: string;
  author: string;
  text: string;
  kind: string;
  reply_draft?: string | null;
  reply_status: string;
  make_idea?: boolean;
};

export function InboxPage() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [platform, setPlatform] = useState("");
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState<Item | null>(null);
  const [draft, setDraft] = useState("");

  const load = () => {
    const params = new URLSearchParams();
    if (platform) params.set("platform", platform);
    if (kind) params.set("kind", kind);
    fetch(`/api/inbox?${params.toString()}`)
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text());
        return (await response.json()) as Item[];
      })
      .then((rows) => {
        setItems(rows);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load inbox"));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform, kind]);

  const open = (item: Item) => {
    setSelected(item);
    setDraft(item.reply_draft ?? "");
  };

  if (error) return <ErrorState title="Inbox unavailable" detail={error} onRetry={load} />;
  if (!items) return <LoadingState label="Loading inbox…" />;

  return (
    <div className="grid min-h-[70vh] grid-cols-[180px_1fr_1.2fr] gap-3">
      <aside className="space-y-2">
        <h1 className="text-lg font-semibold">Inbox</h1>
        <select className="w-full rounded border border-zinc-700 bg-zinc-900 p-1 text-sm" value={platform} onChange={(e) => setPlatform(e.target.value)}>
          <option value="">All platforms</option>
          <option value="instagram">Instagram</option>
          <option value="youtube">YouTube</option>
          <option value="x">X</option>
          <option value="linkedin">LinkedIn</option>
        </select>
        <select className="w-full rounded border border-zinc-700 bg-zinc-900 p-1 text-sm" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">All kinds</option>
          <option value="question">question</option>
          <option value="praise">praise</option>
          <option value="critique">critique</option>
          <option value="spam">spam</option>
          <option value="idea">idea</option>
        </select>
      </aside>
      <section className="overflow-auto rounded-lg border border-zinc-800">
        {items.length === 0 ? (
          <EmptyState title="No comments" detail="Synced comments appear here." />
        ) : (
          items.map((item) => (
            <button
              key={item.id}
              type="button"
              className="block w-full border-b border-zinc-800 px-3 py-2 text-left hover:bg-zinc-900"
              onClick={() => open(item)}
            >
              <div className="flex items-center gap-2">
                <Badge className="border-zinc-700">{item.platform}</Badge>
                <Badge className="border-zinc-700">{item.kind}</Badge>
                <span className="text-xs text-zinc-500">{item.author}</span>
              </div>
              <p className="mt-1 truncate text-sm">{item.text}</p>
            </button>
          ))
        )}
      </section>
      <section className="rounded-lg border border-zinc-800 p-3">
        {selected ? (
          <div className="space-y-3">
            <p className="text-sm text-zinc-400">
              {selected.platform} · {selected.author}
            </p>
            <p>{selected.text}</p>
            <Textarea value={draft} onChange={(event) => setDraft(event.target.value)} />
            <div className="flex flex-wrap gap-2">
              <Button
                variant="ghost"
                onClick={() =>
                  void fetch(`/api/inbox/${selected.id}/draft`, { method: "POST" })
                    .then((r) => r.json())
                    .then((row: Item) => {
                      setDraft(row.reply_draft ?? "");
                      load();
                    })
                }
              >
                Draft reply
              </Button>
              <Button
                onClick={() =>
                  void fetch(`/api/inbox/${selected.id}`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ reply_draft: draft, reply_status: "approved" }),
                  })
                    .then(() => fetch(`/api/inbox/${selected.id}/send`, { method: "POST" }))
                    .then(load)
                }
              >
                Approve & send
              </Button>
              <Button
                variant="ghost"
                onClick={() =>
                  void fetch(`/api/inbox/${selected.id}`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ reply_status: "ignored" }),
                  }).then(load)
                }
              >
                Ignore
              </Button>
              {selected.make_idea ? (
                <Button variant="ghost" onClick={() => void fetch(`/api/inbox/${selected.id}/idea`, { method: "POST" }).then(load)}>
                  Make idea
                </Button>
              ) : null}
              {selected.platform === "linkedin" ? (
                <Button variant="ghost" onClick={() => void navigator.clipboard.writeText(draft)}>
                  Copy reply
                </Button>
              ) : null}
            </div>
          </div>
        ) : (
          <EmptyState title="Select a comment" detail="Drafts stay unsent until you approve." />
        )}
      </section>
    </div>
  );
}
