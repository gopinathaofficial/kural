import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { request } from "../../api/http";
import { filmPath, paths } from "../../nav";
import { sketchUrl, statusText, type Film } from "./data";
import { Frame, useRunner } from "./Frame";

const styles = [["auto", "Let Claude choose"], ["3d", "Real 3D"], ["paper", "Paper cut"], ["2d", "2D motion"]] as const;

export function Page() {
  const go = useNavigate();
  const runner = useRunner();
  const [style, setStyle] = useState<string>("auto");
  const films = useQuery({ queryKey: ["films"], refetchInterval: 8000, queryFn: async () => await request("/films") as Film[] });
  const start = useMutation({
    mutationFn: async (body: object) => await request("/films", { method: "POST", body: JSON.stringify(body) }) as Film,
    onSuccess: film => void go(filmPath(film.id)),
  });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    start.mutate({ topic: form.get("topic"), notes: form.get("notes"), seconds: Number(form.get("seconds")), style });
  }
  return <Frame>
    <section className="cut-start">
      <form onSubmit={submit}>
        <h1>What should we make today?</h1>
        <label htmlFor="topic" className="sr-only">Topic</label>
        <textarea id="topic" name="topic" rows={3} required minLength={3} maxLength={2000} placeholder="A topic, a question, or a script you already have" />
        <fieldset><legend>Look</legend><div className="cut-choices">{styles.map(([key, name]) =>
          <button key={key} type="button" aria-pressed={style === key} onClick={() => setStyle(key)}>{name}</button>)}</div></fieldset>
        <div className="cut-pair">
          <label>Length<select name="seconds" defaultValue="45"><option value="30">About 30 seconds</option><option value="45">About 45 seconds</option><option value="60">About 60 seconds</option><option value="80">About 80 seconds</option></select></label>
          <label>Anything else Claude should know?<input name="notes" maxLength={4000} /></label>
        </div>
        {start.error && <p role="alert" className="cut-problem">{start.error.message}</p>}
        <div className="cut-row"><button className="main" disabled={start.isPending || !runner.data?.online}>{start.isPending ? "Starting…" : "Start"}</button>
          <Link to={paths.create}>Use the classic workflow</Link></div>
      </form>
    </section>
    <section className="cut-films">
      <h2>Your films</h2>
      {films.error && <p role="alert" className="cut-problem">{films.error.message}</p>}
      {films.data?.length === 0 && <p>Nothing yet. Your first film will appear here.</p>}
      <ul>{films.data?.map(film => {
        const shot = film.state.storyboard?.shots[0];
        return <li key={film.id}><Link to={filmPath(film.id)}>
          {shot ? <img src={sketchUrl(film, shot)} alt="" loading="lazy" /> : <span className="cut-blank" />}
          <strong>{film.state.storyboard?.title ?? film.topic}</strong>
          <span className={film.status === "you" ? "cut-you" : ""}>{statusText(film)}</span>
        </Link></li>;
      })}</ul>
    </section>
  </Frame>;
}
