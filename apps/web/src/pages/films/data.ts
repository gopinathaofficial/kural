import { useEffect, useState } from "react";
import type { FilmOut } from "../../api/generated";
import { request } from "../../api/http";

export type Shot = { id: string; line: string; picture: string; seconds: number };
export type Storyboard = {
  title: string; hook: string; style: string; look: string; why: string; shots: Shot[];
  sources: { claim: string; url: string; title: string }[];
};
export type Piece = { id: string; title: string; status: string; ok: boolean; session: string | null; notes: string };
export type FilmState = {
  topic: string; folder?: string; round?: number; message?: string; said?: string; sketched?: number;
  storyboard?: Storyboard | null; pieces?: Piece[];
  video?: { file: string; v: number; seconds: number } | null;
};
export type Film = Omit<FilmOut, "state"> & { state: FilmState };
export type Detail = {
  call?: string; as?: string; ok?: boolean; ms?: number; output?: string; command?: string; change?: string;
  before?: string; why?: string; file?: string; v?: number; notes?: string; note?: string; prompt?: string; input?: string;
};
export type FilmEvent = {
  seq: number; at: string; who: "claude" | "cursor" | "kural" | "you"; piece: string | null; kind: string; text: string; detail: Detail;
};

export const stages: Record<string, string> = {
  planning: "Writing the story", storyboard: "Storyboard", preparing: "Preparing the work", building: "Building",
  reviewing: "Reviewing", finishing: "Finishing the film", final: "Final look", done: "Done",
};
export function statusText(film: Film) {
  const stage = stages[film.stage] ?? film.stage;
  switch (film.status) {
    case "you": return film.stage === "storyboard" ? "Storyboard ready for you" : film.stage === "final" ? "Film ready for you" : "Needs your decision";
    case "paused": return `Paused: ${stage.toLowerCase()}`;
    case "waiting": return "Waiting for your allowance to reset";
    case "failed": return "Stopped by a problem";
    case "stopped": return "Stopped";
    case "done": return "Done";
    default: return stage;
  }
}
export const fileUrl = (film: Film, path: string, version?: number) =>
  `/api/films/${encodeURIComponent(film.id)}/files/${path.split("/").map(encodeURIComponent).join("/")}${version ? `?v=${version}` : ""}`;
export const sketchUrl = (film: Film, shot: Shot) => fileUrl(film, `sketches/${shot.id}.svg`, film.state.sketched);
export const act = async (id: string, action: string, note = "") =>
  await request(`/films/${encodeURIComponent(id)}/act`, { method: "POST", body: JSON.stringify({ action, note }) }) as Film;

/** The film and everything said and done on it, live. The browser reconnects by itself. */
export function useFilm(id: string) {
  const [film, setFilm] = useState<Film | null>(null);
  const [events, setEvents] = useState<FilmEvent[]>([]);
  const [live, setLive] = useState(false);
  const [missing, setMissing] = useState("");
  useEffect(() => {
    const stream = new EventSource(`/api/films/${encodeURIComponent(id)}/events`);
    stream.onopen = () => setLive(true);
    stream.onerror = () => {
      setLive(false);
      // A refused stream never retries, so find out why and say it.
      if (stream.readyState === EventSource.CLOSED) {
        request(`/films/${encodeURIComponent(id)}`).then(() => setMissing("The live view closed. Reload the page."),
          (error: unknown) => setMissing(error instanceof Error ? error.message : "This film can't be opened."));
      }
    };
    stream.onmessage = message => {
      const data = JSON.parse(String(message.data)) as
        { type: "past"; events: FilmEvent[]; film: Film } | { type: "event"; event: FilmEvent } | { type: "film"; film: Film };
      if (data.type === "past") { setEvents(data.events); setFilm(data.film); }
      else if (data.type === "event") setEvents(old => [...old.slice(-1999), data.event]);
      else setFilm(data.film);
    };
    return () => stream.close();
  }, [id]);
  return { film, events, live, missing, setFilm };
}
