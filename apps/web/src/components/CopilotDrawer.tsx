import { useEffect, useRef, useState } from "react";
import { Button } from "./ui";

type ChatItem = {
  role: "user" | "assistant" | "tool";
  text: string;
  name?: string;
  args?: unknown;
  result?: unknown;
};

const SUGGESTIONS = [
  "Suggest slots for Instagram this week",
  "Create a carousel about CAP theorem and schedule it for next Tuesday 7pm IST",
  "Show analytics overview",
];

export function CopilotDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [input, setInput] = useState("");
  const [items, setItems] = useState<ChatItem[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [items, open]);

  if (!open) return null;

  const send = async (message: string) => {
    if (!message.trim() || busy) return;
    setBusy(true);
    setItems((prev) => [...prev, { role: "user", text: message }]);
    setInput("");
    const response = await fetch("/api/copilot/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ conversation_id: conversationId, message }),
    });
    const reader = response.body?.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let assistant = "";
    if (reader) {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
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
              if (last?.role === "tool") last.result = payload.result;
              return next;
            });
          } else if (payload.event === "token") {
            assistant += payload.text ?? "";
          }
        }
      }
    }
    if (assistant) setItems((prev) => [...prev, { role: "assistant", text: assistant.trim() }]);
    setBusy(false);
  };

  return (
    <aside className="flex w-80 shrink-0 flex-col border-l border-zinc-800 bg-zinc-950">
      <div className="flex items-center justify-between border-b border-zinc-800 px-3 py-2">
        <p className="text-sm font-medium">Copilot</p>
        <button type="button" className="text-xs text-zinc-500" onClick={onClose}>
          Close
        </button>
      </div>
      <div className="flex-1 space-y-2 overflow-auto p-3 text-sm">
        {items.map((item, index) => (
          <div key={`${item.role}-${index}`} className="rounded border border-zinc-800 p-2">
            {item.role === "tool" ? (
              <details>
                <summary className="cursor-pointer text-xs text-sky-300">Tool: {item.name}</summary>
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
              className="rounded border border-zinc-800 px-2 py-0.5 text-[11px] text-zinc-400"
              onClick={() => void send(suggestion)}
            >
              {suggestion}
            </button>
          ))}
        </div>
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void send(input);
          }}
        >
          <input
            className="min-w-0 flex-1 rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask Copilot"
          />
          <Button type="submit" disabled={busy}>
            Send
          </Button>
        </form>
        <p className="text-[11px] text-zinc-600">Ctrl+K opens the palette. Use Copilot here or a suggestion.</p>
      </div>
    </aside>
  );
}
