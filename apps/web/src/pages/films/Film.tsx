import { useMutation } from "@tanstack/react-query";
import { lazy, Suspense, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import { paths } from "../../nav";
import { act, fileUrl, sketchUrl, stages, statusText, useFilm, type Film as FilmType, type FilmEvent, type Storyboard } from "./data";
import { Frame } from "./Frame";
import { Log } from "./Log";

const Terminal = lazy(async () => ({ default: (await import("./Terminal")).Terminal }));
type Order = (action: string, note?: string) => void;

function Ask({ label, start = "", button, busy, send }: { label: string; start?: string; button: string; busy: boolean; send: (note: string) => void }) {
  const [text, setText] = useState(start);
  function submit(event: FormEvent) {
    event.preventDefault();
    send(text.trim());
    setText("");
  }
  return <form className="cut-ask" onSubmit={submit}>
    <label htmlFor="note">{label}</label>
    <textarea id="note" rows={2} value={text} maxLength={4000} required onChange={e => setText(e.target.value)} />
    <button disabled={busy || !text.trim()}>{button}</button>
  </form>;
}

function Wall({ film, board, order, busy }: { film: FilmType; board: Storyboard; order: Order; busy: boolean }) {
  const [shot, setShot] = useState<string | null>(null);
  const total = Math.round(board.shots.reduce((sum, s) => sum + s.seconds, 0));
  return <>
    <section className="cut-pitch">
      <div><h1>{board.title}</h1><p className="cut-hook">“{board.hook}”</p><p>{board.look}</p>{board.why && <p>{board.why}</p>}
        <p>{board.shots.length} shots, about {total} seconds. The drawings are rough; the film will look finished.</p></div>
      <div className="cut-decide">
        <button className="main" disabled={busy} onClick={() => order("approve")}>Approve and build</button>
        <Ask key={shot ?? "all"} label={shot ? `What should change in shot ${Number(shot)}?` : "Or say what should change"} start={shot ? `Shot ${Number(shot)}: ` : ""}
          button="Send to Claude" busy={busy} send={note => order("change", note)} />
      </div>
    </section>
    <ol className="cut-wall">{board.shots.map((s, i) => <li key={s.id}>
      <button aria-pressed={shot === s.id} onClick={() => setShot(shot === s.id ? null : s.id)}>
        <img src={sketchUrl(film, s)} alt={s.picture} /><span>{i + 1} · {s.seconds} s</span>
        <strong>{s.line || "No words"}</strong><em>{s.picture}</em>
      </button></li>)}</ol>
    {board.sources.length > 0 && <section className="cut-sources"><h2>Where the facts come from</h2>
      <ul>{board.sources.map((s, i) => <li key={i}>{s.claim} <a href={s.url} target="_blank" rel="noreferrer noopener">{s.title || new URL(s.url).hostname}</a></li>)}</ul></section>}
  </>;
}

function Pane({ film, who, piece = "", events, order, tabs }: {
  film: FilmType; who: "claude" | "cursor"; piece?: string; events: FilmEvent[]; order: Order; tabs?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const name = who === "claude" ? "Claude" : "Cursor";
  const started = who === "claude" ? events.length > 0 : !!film.state.pieces?.find(p => p.id === piece)?.session;
  const working = film.status === "working" && events.some(e => e.kind === "start") && events.at(-1)?.kind !== "turn";
  async function takeOver() {
    if (film.status === "working") await act(film.id, "pause");
    setOpen(true);
  }
  return <section className="cut-pane" aria-label={name}>
    <header><i className={working ? "on" : ""} /><h2>{name}</h2>{tabs}
      {open ? <span className="cut-pair-buttons"><button onClick={() => setOpen(false)}>Close</button>
        {!["you", "done", "working"].includes(film.status) && <button className="main" onClick={() => { setOpen(false); order("resume"); }}>Hand back</button>}</span>
        : started && <button onClick={() => void takeOver()}>{film.status === "working" ? "Pause and take over" : "Take over"}</button>}
    </header>
    {open ? <Suspense fallback={<p>Opening…</p>}><Terminal who={who} film={film.id} piece={piece} /></Suspense>
      : <Log film={film} events={events} empty={who === "claude" ? "Claude is getting ready." : "Starts when you approve the storyboard."} />}
  </section>;
}

function Bench({ film, events, order, busy }: { film: FilmType; events: FilmEvent[]; order: Order; busy: boolean }) {
  const { state } = film;
  const [shot, setShot] = useState(-1);
  const [picked, setPicked] = useState("");
  const [talk, setTalk] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const shots = state.storyboard?.shots ?? [];
  const pieces = state.pieces ?? [];
  const latest = events.filter(e => e.kind === "picture").at(-1);
  const piece = pieces.find(p => p.id === picked) ?? pieces.find(p => p.status === "building") ?? pieces[0];
  const total = shots.reduce((sum, s) => sum + s.seconds, 0) || 1;
  function pick(index: number) {
    setShot(index);
    if (video.current && state.video) {
      video.current.currentTime = shots.slice(0, index).reduce((sum, s) => sum + s.seconds, 0) / total * state.video.seconds;
    }
  }
  const selected = shots[shot];
  const deciding = film.status === "you";
  return <>
    <div className="cut-bench">
      <section className="cut-stage" aria-label="Picture">
        {state.video ? <video ref={video} key={state.video.v} src={fileUrl(film, state.video.file, state.video.v)} controls playsInline preload="metadata" />
          : selected ? <img src={sketchUrl(film, selected)} alt={selected.picture} />
          : latest?.detail.file ? <img src={fileUrl(film, latest.detail.file, latest.detail.v)} alt="Latest stills" />
          : shots[0] ? <img src={sketchUrl(film, shots[0])} alt={shots[0].picture} /> : <div className="cut-empty" />}
        <div className="cut-words">
          <p>{selected ? `Shot ${shot + 1} of ${shots.length}` : statusText(film)}</p>
          <h1>{selected ? selected.line : state.storyboard?.title ?? film.topic}</h1>
          <p>{selected ? selected.picture : state.message || (film.status === "working" ? `${stages[film.stage]}${film.stage === "building" && (state.round ?? 1) > 1 ? `, round ${state.round}` : ""}. You can close this page; the work carries on.` : "")}</p>
          {deciding && film.stage === "final" && state.said && <details><summary>What Claude says about it</summary><p className="cut-said">{state.said}</p></details>}
          <div className="cut-row">
            {deciding && <button className="main" disabled={busy} onClick={() => order("approve")}>{film.stage === "final" ? "Approve film" : "Use them as they are"}</button>}
            {film.status === "working" && <button disabled={busy} onClick={() => order("pause")}>Pause</button>}
            {["paused", "failed", "stopped", "waiting"].includes(film.status) && <button className="main" disabled={busy} onClick={() => order("resume")}>Carry on</button>}
            {film.status !== "stopped" && <button aria-expanded={talk} onClick={() => setTalk(!talk)}>{deciding || film.status === "done" ? "Ask for a change" : "Tell Claude something"}</button>}
            {["working", "paused", "waiting"].includes(film.status) && <button disabled={busy} onClick={() => { if (confirm("Stop this film? You can carry on later.")) order("stop"); }}>Stop</button>}
          </div>
          {talk && <Ask key={shot} label={film.status === "working" ? "Claude reads this at its next step" : "What should change?"} start={selected ? `Shot ${shot + 1}: ` : ""}
            button="Send" busy={busy} send={note => { order("change", note); setTalk(false); }} />}
        </div>
      </section>
      <div className="cut-deck">
        <Pane film={film} who="claude" events={events.filter(e => e.who !== "cursor")} order={order} />
        <Pane key={piece?.id ?? ""} film={film} who="cursor" piece={piece?.id} order={order}
          events={events.filter(e => e.who === "cursor" && e.piece === piece?.id)}
          tabs={pieces.length > 0 && <div className="cut-tabs" role="group" aria-label="Pieces">{pieces.map(p =>
            <button key={p.id} aria-pressed={p.id === piece?.id} onClick={() => setPicked(p.id)}>
              {p.title}<small>{p.ok ? "good" : p.status}</small></button>)}</div>} />
      </div>
    </div>
    {shots.length > 0 && <div className="cut-time"><ol>{shots.map((s, i) => <li key={s.id} style={{ flexGrow: s.seconds }}>
      <button aria-pressed={shot === i} aria-label={`Shot ${i + 1}: ${s.line}`} onClick={() => shot === i ? setShot(-1) : pick(i)}>
        <img src={sketchUrl(film, s)} alt="" /><span>{i + 1}</span></button></li>)}</ol></div>}
  </>;
}

export function Film() {
  const { filmId = "" } = useParams();
  const { film, events, live, missing, setFilm } = useFilm(filmId);
  const send = useMutation({
    mutationFn: ({ action, note }: { action: string; note?: string }) => act(filmId, action, note),
    onSuccess: setFilm,
  });
  const order: Order = (action, note) => send.mutate({ action, note });
  const tools = <div className="cut-tools">{film && <span role="status">{statusText(film)}{!live && ", reconnecting…"}</span>}
    {film?.trace_id && <Link to={`${paths.history}/${film.trace_id}`}>Every step</Link>}</div>;
  if (!film) return <Frame>{missing ? <section className="cut-films"><h1>{missing}</h1><Link to={paths.films}>All films</Link></section>
    : <p role="status" className="cut-loading">Opening the film…</p>}</Frame>;
  const board = film.state.storyboard;
  return <Frame tools={tools}>
    {send.error && <p role="alert" className="cut-off">{send.error.message}</p>}
    {film.stage === "storyboard" && film.status === "you" && board
      ? <Wall key={film.state.sketched} film={film} board={board} order={order} busy={send.isPending} />
      : <Bench film={film} events={events} order={order} busy={send.isPending} />}
  </Frame>;
}
