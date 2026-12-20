import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { request } from "../../api/http";
import { studio, type InboxItem } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { formatStatus, formatWhen } from "../../lib/format";

export function InboxPage() {
  const client = useQueryClient();
  const [platform, setPlatform] = useState("");
  const [unread, setUnread] = useState(false);
  const [selected, setSelected] = useState<InboxItem | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const inbox = useQuery(studio.inbox(platform));
  const rows = (inbox.data ?? []).filter(item => !unread || item.reply_status !== "sent");

  const open = (item: InboxItem) => {
    setSelected(item);
    setDraft(item.reply_draft ?? "");
    setError("");
  };

  async function saveDraft() {
    if (!selected) return;
    try {
      await request(`/inbox/${encodeURIComponent(selected.id)}`, {
        method: "PATCH", body: JSON.stringify({ reply_draft: draft }),
      });
      void client.invalidateQueries({ queryKey: ["inbox"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the reply draft.");
    }
  }

  async function send() {
    if (!selected) return;
    setError("");
    try {
      await request(`/inbox/${encodeURIComponent(selected.id)}`, {
        method: "PATCH", body: JSON.stringify({ reply_draft: draft, reply_status: "approved" }),
      });
      const result = await request(`/inbox/${encodeURIComponent(selected.id)}/send`, { method: "POST" }) as { reply_status?: string };
      if (result.reply_status && result.reply_status !== "sent") {
        throw new Error(`Send returned ${result.reply_status}. The draft is still here.`);
      }
      setConfirming(false);
      void client.invalidateQueries({ queryKey: ["inbox"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Send failed. The draft is still here.");
    }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Inbox" />
    <div className="list-filters">
      <label>Account<select value={platform} onChange={event => setPlatform(event.target.value)}>
        <option value="">All platforms</option>
        <option value="instagram">Instagram</option>
        <option value="youtube">YouTube</option>
        <option value="x">X</option>
        <option value="linkedin">LinkedIn</option>
      </select></label>
      <label className="action-row"><input type="checkbox" checked={unread} onChange={event => setUnread(event.target.checked)} /> Unread</label>
    </div>
    <AsyncPanel query={inbox} name="inbox">
      <div className="inbox-layout">
        <div>
          {rows.length === 0 && <p className="notice">No comments synced yet.</p>}
          {rows.map(item => <button key={item.id} className="home-row" onClick={() => open(item)}>
            <span className="row-title">{item.author}</span>
            <span className="meta">{item.platform} · {formatStatus(item.reply_status)}</span>
          </button>)}
        </div>
        <div className="studio-stack">
          {selected ? <>
            <p className="meta">{selected.platform} · {selected.account_id || "Account unavailable"} · {formatWhen(selected.ts)}</p>
            <p className="reading">{selected.text}</p>
            {selected.owner_post_id || selected.post_id
              ? <p className="meta">Original post {selected.owner_post_id || selected.post_id}</p>
              : <p className="meta">Original post link unavailable.</p>}
            <label>Reply draft<textarea value={draft} onChange={event => setDraft(event.target.value)} /></label>
            {error && <p role="alert" className="failure">{error}</p>}
            <div className="action-row">
              <button className="control" onClick={() => void request(`/inbox/${encodeURIComponent(selected.id)}/draft`, { method: "POST" })
                .then(row => { const item = row as InboxItem; setDraft(item.reply_draft ?? draft); })
                .catch((err: unknown) => setError(err instanceof Error ? err.message : "Could not draft a reply."))}>Suggest</button>
              <button className="control" onClick={() => void saveDraft()}>Save draft</button>
              <button className="control primary" disabled={!draft.trim()} onClick={() => setConfirming(true)}>Review send</button>
            </div>
          </> : <p className="meta">Select a conversation. Drafts stay unsent until you confirm.</p>}
        </div>
      </div>
    </AsyncPanel>
    {confirming && selected && <Overlay kind="dialog" title="Send reply?" onClose={() => setConfirming(false)}>
      <p>Send this reply to {selected.author} on {selected.platform}?</p>
      <p className="meta">Destination account {selected.account_id || "unavailable"} · post {selected.owner_post_id || selected.post_id || "unavailable"}</p>
      <p className="reading">{draft}</p>
      {error && <p role="alert" className="failure">{error}</p>}
      <div className="action-row">
        <button className="control" onClick={() => setConfirming(false)}>Keep draft</button>
        <button className="control primary" onClick={() => void send()}>Confirm send</button>
      </div>
    </Overlay>}
  </section>;
}
