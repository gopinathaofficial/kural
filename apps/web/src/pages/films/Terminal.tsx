import { FitAddon } from "@xterm/addon-fit";
import { Terminal as Screen } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { useEffect, useRef } from "react";

/** A real terminal. Closing the page leaves the program running. */
export function Terminal({ who, film = "", piece = "" }: { who: "claude" | "cursor"; film?: string; piece?: string }) {
  const place = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!place.current) return;
    const screen = new Screen({
      fontFamily: '"JetBrains Mono", monospace', fontSize: 13, cursorBlink: true, scrollback: 5000,
      theme: { background: "#1b1319", foreground: "#f8f0f4", cursor: "#ff7d6b", selectionBackground: "#5b4357" },
    });
    const fit = new FitAddon();
    screen.loadAddon(fit);
    screen.open(place.current);
    fit.fit();
    const query = new URLSearchParams({ who, film, piece, cols: String(screen.cols), rows: String(screen.rows) });
    const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/terminal?${query}`);
    let ended = false;
    socket.onmessage = message => {
      const data = JSON.parse(String(message.data)) as { type: string; text: string };
      if (data.type === "term_out") screen.write(data.text);
      else { ended = true; screen.write(`\r\n\x1b[33m${data.text}\x1b[0m\r\n`); }
    };
    socket.onclose = () => { if (!ended) screen.write("\r\n\x1b[33mDisconnected. Your session is still running; open it again to continue.\x1b[0m\r\n"); };
    const send = (body: object) => { if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(body)); };
    screen.onData(text => send({ type: "term_in", text }));
    screen.onResize(({ cols, rows }) => send({ type: "term_size", cols, rows }));
    const resize = new ResizeObserver(() => fit.fit());
    resize.observe(place.current);
    screen.focus();
    return () => { ended = true; resize.disconnect(); socket.close(); screen.dispose(); };
  }, [who, film, piece]);
  return <div className="cut-terminal" ref={place} aria-label={`${who === "claude" ? "Claude" : "Cursor"} terminal`} role="group" />;
}
