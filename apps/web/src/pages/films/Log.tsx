import { useEffect, useRef } from "react";
import { fileUrl, stages, type Film, type FilmEvent } from "./data";

const verbs: Record<string, string> = { run: "Ran", edit: "Changed", read: "Looked at", tool: "" };
const doing: Record<string, string> = { run: "Running", edit: "Changing", read: "Looking at", tool: "" };
const time = (ms = 0) => ms < 1000 ? "" : ms < 90_000 ? `${Math.round(ms / 1000)} s` : `${Math.round(ms / 60_000)} min`;

function Row({ event, film, busy }: { event: FilmEvent; film: Film; busy: boolean }) {
  const { detail, kind, text } = event;
  if (kind === "say") return <li className="say">{text}</li>;
  if (kind === "start") return busy ? <li className="now">{doing[detail.as ?? ""]} {text}</li> : null;
  if (kind === "picture" && detail.file) {
    const url = fileUrl(film, detail.file, detail.v);
    return <li><a href={url} target="_blank" rel="noreferrer"><img src={url} alt="New stills" loading="lazy" /></a></li>;
  }
  if (kind === "stage") return <li className="mark">{stages[text] ?? text}</li>;
  if (kind === "turn") return detail.ok === false ? null : <li className="mark">Finished after {time(detail.ms) || "a moment"}</li>;
  if (kind === "decision") return <li className="you">You: {text}{detail.note && `. ${detail.note}`}</li>;
  if (kind === "error") return <li className="bad">{text}</li>;
  const more = [detail.why, detail.command && detail.command !== text ? detail.command : "", detail.notes, detail.before && `Before:\n${detail.before}`,
    detail.change && `Now:\n${detail.change}`, detail.input, detail.output].filter(Boolean).join("\n\n");
  const line = <>{verbs[kind]} {text}{detail.ok === false && kind !== "check" && kind !== "verdict" && <b> (didn't work)</b>} <i>{time(detail.ms)}</i></>;
  return <li className={detail.ok === false ? "bad" : ""}>{more ? <details><summary>{line}</summary><pre>{more}</pre></details> : line}</li>;
}

export function Log({ film, events, empty }: { film: Film; events: FilmEvent[]; empty: string }) {
  const box = useRef<HTMLOListElement>(null);
  const stuck = useRef(true);
  const last = events.at(-1)?.seq;
  useEffect(() => { if (stuck.current && box.current) box.current.scrollTop = box.current.scrollHeight; }, [last]);
  const finished = new Set(events.filter(e => e.kind !== "start").map(e => e.detail.call).filter(Boolean));
  const ended = events.filter(e => e.kind === "turn").at(-1)?.seq ?? 0;
  return <ol className="cut-log" ref={box} tabIndex={0} aria-label="Activity"
    onScroll={e => { const el = e.currentTarget; stuck.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}>
    {events.length === 0 && <li className="mark">{empty}</li>}
    {events.slice(-400).map(event => event.kind === "start" && finished.has(event.detail.call) ? null :
      <Row key={event.seq} event={event} film={film} busy={film.status === "working" && event.seq > ended} />)}
  </ol>;
}
