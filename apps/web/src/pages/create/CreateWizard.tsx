import { useMemo, useState } from "react";
import { useNavigate } from "react-router";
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
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [sourceKind, setSourceKind] = useState<"topic" | "url" | "repo" | "media">("topic");
  const [value, setValue] = useState("");
  const [title, setTitle] = useState("");
  const [formats, setFormats] = useState<string[]>(FORMATS.map((item) => item.id));
  const [pillar, setPillar] = useState("backend");
  const [audience, setAudience] = useState("intermediate");
  const [seconds, setSeconds] = useState(45);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canNext = useMemo(() => {
    if (step === 1) return value.trim().length > 0;
    if (step === 2) return formats.length > 0;
    return true;
  }, [formats.length, step, value]);

  const toggle = (id: string) => {
    setFormats((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  };

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: title.trim() || value.trim(),
          pillar,
          source: { kind: sourceKind, value: value.trim() },
          formats,
          target_seconds: seconds,
          audience,
          auto_pack: true,
        }),
      });
      if (!response.ok) throw new Error(await response.text());
      const body = (await response.json()) as { project_id: string };
      navigate(`/projects/${body.project_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start project");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Create</h1>
        <p className="text-sm text-zinc-400">Step {step} of 3</p>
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
            <Input id="source-value" value={value} onChange={(event) => setValue(event.target.value)} placeholder="How hash maps handle collisions" />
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
                  type="button"
                  onClick={() => toggle(item.id)}
                  className={`rounded-lg border px-3 py-4 text-left text-sm ${on ? "border-sky-400 bg-sky-950/40" : "border-zinc-800 bg-zinc-900"}`}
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
          <Field label="Duration (seconds)" htmlFor="seconds">
            <Input id="seconds" type="number" value={seconds} onChange={(event) => setSeconds(Number(event.target.value) || 45)} />
          </Field>
        </div>
      ) : null}
      {step === 3 ? (
        <div className="space-y-2 rounded-lg border border-zinc-800 p-4 text-sm">
          <p>
            <span className="text-zinc-500">Source:</span> {sourceKind} / {value}
          </p>
          <p>
            <span className="text-zinc-500">Formats:</span> {formats.join(", ")}
          </p>
          <p>
            <span className="text-zinc-500">Pillar:</span> {pillar} · {audience} · {seconds}s
          </p>
        </div>
      ) : null}
      {error ? <p className="text-sm text-red-300">{error}</p> : null}
      <div className="flex gap-2">
        {step > 1 ? (
          <Button variant="ghost" onClick={() => setStep((value) => value - 1)}>
            Back
          </Button>
        ) : null}
        {step < 3 ? (
          <Button disabled={!canNext} onClick={() => setStep((value) => value + 1)}>
            Next
          </Button>
        ) : (
          <Button disabled={busy} onClick={() => void start()}>
            {busy ? "Starting…" : "Start project"}
          </Button>
        )}
      </div>
    </section>
  );
}
