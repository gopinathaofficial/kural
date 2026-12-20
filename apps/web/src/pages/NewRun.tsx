import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { getClient } from "../api/client";
import type { Audience } from "../api/types";
import { Button, Field, Input, Select } from "../components/ui";

export function NewRun() {
  const navigate = useNavigate();
  const [topic, setTopic] = useState("");
  const [audience, setAudience] = useState<Audience>("intermediate");
  const [angle, setAngle] = useState("");
  const [seconds, setSeconds] = useState(45);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!topic.trim()) {
      setError("Topic is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const { runId } = await getClient().createRun({
        topic: topic.trim(),
        audience,
        angle: angle.trim(),
        target_seconds: seconds,
        auto_approve: false,
      });
      navigate(`/runs/${runId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create run");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="max-w-xl">
      <h1 className="text-xl font-semibold tracking-tight">New run</h1>
      <p className="mt-1 text-sm text-zinc-500">The pipeline researches the topic, writes a reel, and pauses for approval.</p>

      <form className="mt-6 space-y-4" onSubmit={(event) => void onSubmit(event)}>
        <Field label="Topic" htmlFor="topic">
          <Input
            id="topic"
            name="topic"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="How does a hash map work"
            required
          />
        </Field>

        <Field label="Audience" htmlFor="audience">
          <Select id="audience" value={audience} onChange={(event) => setAudience(event.target.value as Audience)}>
            <option value="beginner">beginner</option>
            <option value="intermediate">intermediate</option>
            <option value="senior">senior</option>
          </Select>
        </Field>

        <Field label="Angle" htmlFor="angle" hint="Optional. Example: interview prep, mental model, gotcha.">
          <Input id="angle" value={angle} onChange={(event) => setAngle(event.target.value)} placeholder="interview prep" />
        </Field>

        <Field label="Duration" htmlFor="duration" hint={`${seconds} seconds · word budget ${Math.round(seconds * 2.6)}`}>
          <input
            id="duration"
            type="range"
            min={20}
            max={90}
            value={seconds}
            onChange={(event) => setSeconds(Number(event.target.value))}
            className="w-full accent-sky-400"
          />
        </Field>

        {error ? <p className="text-sm text-red-400">{error}</p> : null}

        <Button type="submit" disabled={submitting}>
          {submitting ? "Creating…" : "Create run"}
        </Button>
      </form>
    </section>
  );
}
