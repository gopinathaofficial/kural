import { useEffect, useRef, useState } from "react";
import { studio } from "../api/studio";
import { Overlay } from "./Studio";

type ChatItem = {
  role: "user" | "assistant" | "tool";
  text: string;
  name?: string;
  args?: unknown;
  result?: unknown;
};

const SUGGESTIONS = [
  "Suggest slots for Instagram this week",

  "Show analytics overview",
];

export function CopilotDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [input, setInput] = useState("");
  const [items, setItems] = useState<ChatItem[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const bottom = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" });
  }, [items, open]);

  if (!open) return null;

  const stream = async (message: string) => {
    const reader = await studio.assistant(message, conversationId);
    const decoder = new TextDecoder();
    let buffer = "";
    let assistant = "";
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        buffer = buffer.replaceAll("\r\n", "\n");
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          const line = part.split("\n").find((entry) => entry.startsWith("data: "));
          if (!line) continue;
          const payload = JSON.parse(line.slice(6)) as {
            event?: string;
            text?: string;
            name?: string;
            args?: unknown;
            result?: unknown;
            conversation_id?: string;
          };
          if (payload.conversation_id) setConversationId(payload.conversation_id);
          if (payload.event === "tool_call") {
            setItems((prev) => [...prev, { role: "tool", text: payload.name ?? "tool", name: payload.name, args: payload.args }]);
          } else if (payload.event === "tool_result") {
            setItems((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "tool") next[next.length - 1] = { ...last, result: payload.result };
              return next;
            });
          } else if (payload.event === "token") {
            assistant += payload.text ?? "";
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
    if (!assistant) throw new Error("The assistant did not return a response.");
    setItems((prev) => [...prev, { role: "assistant", text: assistant.trim() }]);
  };

  const send = async () => {
    if (!input.trim() || busy) return;
    setBusy(true);
    setError("");
    setItems(prev => [...prev, { role: "user", text: input }]);
    try {
      await stream(input);
      setInput("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant unavailable.");
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  };

  return (
    <Overlay title="Assistant" onClose={onClose}>
      <p className="meta">Scope: studio. Check any proposed changes in the project before approval. Chat responses do not confirm saved changes.</p>
      <div className="flex-1 space-y-2 overflow-auto p-3 text-sm">
        {items.map((item, index) => (
          <div key={`${item.role}-${index}`} className="rounded border border-zinc-800 p-2">
            {item.role === "tool" ? (
              <details>
                <summary className="quiet">Tool: {item.name}</summary>
                <pre className="mt-1 overflow-auto text-[11px] text-zinc-400">{JSON.stringify({ args: item.args, result: item.result }, null, 2)}</pre>
              </details>
            ) : (
              <p className={item.role === "user" ? "text-zinc-100" : "text-zinc-300"}>{item.text}</p>
            )}
          </div>
        ))}
        <div ref={bottom} />
      </div>
      <div className="space-y-2 border-t border-zinc-800 p-3">
        <div className="flex flex-wrap gap-1">
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="control"
              disabled={busy}
              onClick={() => { setInput(suggestion); setConfirming(false); }}
            >
              {suggestion}
            </button>
          ))}
        </div>
        <form
          className="studio-stack"
          onSubmit={(event) => {
            event.preventDefault();
            if (confirming) void send();
            else setConfirming(true);
          }}
        >
          <label>Message<textarea
            disabled={busy}
            value={input}
            onChange={(event) => { setConfirming(false); setInput(event.target.value); }}
          /></label>
          {confirming && <p>This sends the request above to the configured assistant and can run studio tools.</p>}
          {error && <p role="alert" className="failure">{error}</p>}
          <button className="control primary" type="submit" disabled={busy || !input.trim()}>
            {busy ? "Sending…" : confirming ? "Confirm and send" : "Review request"}
          </button>
        </form>
      </div>
    </Overlay>
  );
}
