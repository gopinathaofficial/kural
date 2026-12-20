import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";
import { studio, type Idea } from "../../api/studio";
import { AsyncPanel, NotFound } from "../../components/Studio";
import { reportPath } from "../../nav";
import { Button, Field, Input, Select } from "../../components/ui";

const FORMATS = [
  { id: "reel", label: "Reel" },
  { id: "carousel", label: "Carousel" },
  { id: "image_post", label: "Image post" },
  { id: "thread", label: "X thread" },
  { id: "linkedin", label: "LinkedIn" },
  { id: "yt_long", label: "YouTube long" },
  { id: "blog", label: "Blog" },
] as const;

const PILLARS = ["frontend", "backend", "system_design", "dsa", "ai_ml", "infra", "databases"];

export function CreateWizard() {
  const [params] = useSearchParams();
  const id = params.get("idea");
  const location = useLocation();
  const query = useQuery({ ...studio.ideas, enabled: !!id });
  if (!id) return <Wizard key="new" />;
  if (!query.data) return <AsyncPanel page query={query} name="Idea" />;
  const idea = query.data.find(row => row.id === id);
  if (!idea) return <NotFound title="Idea not found" to="/ideas" label="Back to ideas" />;
  const confirmed = params.get("another") === "1" && location.state?.confirmedIdea === id;
  if (!idea.project_ids || (idea.project_ids.length && !confirmed)) {
    return <NotFound title="Check linked projects before creating another" to={`/ideas?idea=${encodeURIComponent(id)}`} label="Open idea" />;
  }
  return <Wizard key={id} idea={idea} />;
}

function Wizard({ idea }: { idea?: Idea }) {
  const navigate = useNavigate();
  const client = useQueryClient();
  const operation = useRef<{ key: string; body: string; pending: boolean } | null>(null);
  const cancel = idea ? `/ideas?idea=${encodeURIComponent(idea.id)}` : "/projects";
  const [step, setStep] = useState(1);
  const [sourceKind, setSourceKind] = useState<"topic" | "url" | "repo" | "media">("topic");
  const [value, setValue] = useState(idea?.title ?? "");
  const [title, setTitle] = useState(idea?.title ?? "");
  const [formats, setFormats] = useState<string[]>([]);
  const [pillar, setPillar] = useState(idea?.pillar ?? "backend");
  const [audience, setAudience] = useState("intermediate");
  const [seconds, setSeconds] = useState(45);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const video = formats.includes("reel");
  const next = () => {
    if (step === 1 && !value.trim()) {
      setError("Enter a source.");
      document.getElementById("source-value")?.focus();
    } else if (step === 2 && !formats.length) {
      setError("Select at least one format.");
      document.getElementById("format-reel")?.focus();
    } else if (step === 2 && video && (!Number.isInteger(seconds) || seconds < 20 || seconds > 90)) {
      setError("Choose a duration from 20 to 90 seconds.");
      document.getElementById("seconds")?.focus();
    } else {
      setError(null);
      setStep(step + 1);
    }
  };

  const toggle = (id: string) => {
    setFormats((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  };

  const start = async () => {
    if (operation.current?.pending) return;
    const input = {
      title: title.trim() || value.trim(), idea_id: idea?.id, pillar,
      source: { kind: sourceKind, value: value.trim() }, formats, audience,
      target_seconds: video ? seconds : undefined,
    };
    const body = JSON.stringify(input);
    if (operation.current?.body !== body) {
      operation.current = { body, key: crypto.randomUUID(), pending: false };
    }
    const submission = operation.current;
    submission.pending = true;
    setBusy(true);
    setError(null);
    try {
      const result = await studio.createProject(input, submission.key);
      await navigate(reportPath(result.run_id, result.project_id), { replace: true });
      for (const key of ["projects", "ideas", "assets", "research", "jobs"]) void client.invalidateQueries({ queryKey: [key] });
    } catch (err) {
      submission.pending = false;
      setError(err instanceof Error ? err.message : "Could not start project");
      setBusy(false);
    }
  };

  return (
    <section className="work-page studio-stack wizard">
      <div>
        {!busy && <Link className="quiet" to={cancel}>Cancel</Link>}
        <h1>New project</h1>
        <p className="meta">Step {step} of 3 · {["Brief", "Formats", "Review"][step - 1]}</p>
        {idea && <p>From idea: {idea.title} · {idea.sources?.length ?? 0} sources</p>}
      </div>
      {step === 1 ? (
        <div className="space-y-4">
          <Field label="Source" htmlFor="source-kind">
            <Select id="source-kind" value={sourceKind} onChange={(event) => setSourceKind(event.target.value as typeof sourceKind)}>
              <option value="topic">Topic</option>
              <option value="url">URL</option>
              <option value="repo">Repo</option>
              <option value="media">Media</option>
            </Select>
          </Field>
          <Field label={sourceKind === "topic" ? "Topic" : sourceKind.toUpperCase()} htmlFor="source-value">
            <Input id="source-value" value={value} onChange={(event) => setValue(event.target.value)} />
          </Field>
          <Field label="Title" htmlFor="title">
            <Input id="title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Optional project title" />
          </Field>
        </div>
      ) : null}
      {step === 2 ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {FORMATS.map((item) => {
              const on = formats.includes(item.id);
              return (
                <button
                  key={item.id}
                  id={`format-${item.id}`}
                  aria-pressed={on}
                  type="button"
                  onClick={() => toggle(item.id)}
                  className={`control ${on ? "primary" : ""}`}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
          <Field label="Pillar" htmlFor="pillar">
            <Select id="pillar" value={pillar} onChange={(event) => setPillar(event.target.value)}>
              {PILLARS.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Audience" htmlFor="audience">
            <Select id="audience" value={audience} onChange={(event) => setAudience(event.target.value)}>
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="senior">Senior</option>
            </Select>
          </Field>
          {video && <Field label="Duration (seconds)" htmlFor="seconds">
            <Input id="seconds" type="number" value={seconds || ""} onChange={(event) => setSeconds(Number(event.target.value))} />
          </Field>}
        </div>
      ) : null}
      {step === 3 ? (
        <div className="studio-stack notice">
          <p>{title.trim() || value}</p>
          <p>
            <span className="text-zinc-500">Source:</span> {sourceKind} / {value}
          </p>
          <p>
            <span className="text-zinc-500">Formats:</span> {formats.join(", ")}
          </p>
          <p>
            <span className="text-zinc-500">Pillar:</span> {pillar} · {audience}{video && ` · ${seconds}s`}
          </p>
          <p>Stops at drafts. No rendering or publishing.</p>
          <p className="meta">The configured research and model providers may receive your brief and source content.</p>
        </div>
      ) : null}
      {error ? <p role="alert" className="failure">{error}</p> : null}
      <div className="flex gap-2">
        {step > 1 ? (
          <Button disabled={busy} variant="ghost" onClick={() => { setError(null); setStep(step - 1); }}>
            Back
          </Button>
        ) : null}
        {step < 3 ? (
          <Button onClick={next}>
            Continue
          </Button>
        ) : (
          <Button disabled={busy} onClick={() => void start()}>
            {busy ? "Starting…" : error ? "Retry" : `Research and draft ${formats.length} format${formats.length === 1 ? "" : "s"}`}
          </Button>
        )}
      </div>
    </section>
  );
}
