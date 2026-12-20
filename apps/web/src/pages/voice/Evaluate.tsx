import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { studio } from "../../api/studio";

type EvalResult = {
  similarity: number; wer: number;
  per_emotion: Record<string, { pitch_std: number; rms_std: number }>;
};

export function Evaluate({ profileId }: { profileId: string }) {
  const samples = useQuery(studio.samples(profileId));
  const [result, setResult] = useState<EvalResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [text, setText] = useState("A Redis key can expire after its TTL.");
  const [cloneUrl, setCloneUrl] = useState<string | null>(null);
  const original = samples.data?.[0];

  async function run() {
    setBusy(true); setError("");
    try {
      const response = await fetch(`/api/voice/profiles/${profileId}/evaluate`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
      });
      if (!response.ok) throw new Error(await response.text() || "Evaluation failed.");
      setResult(await response.json() as EvalResult);
      const preview = await fetch(`/api/voice/profiles/${profileId}/preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, emotion: "neutral" }),
      });
      if (preview.ok) {
        const payload = await preview.json() as { url?: string };
        setCloneUrl(payload.url ?? null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="studio-stack">
    <label>Test sentence<input value={text} onChange={event => setText(event.target.value)} /></label>
    <div className="action-row">
      {original ? <label>Listen to original<audio controls src={original.url} preload="none" /></label>
        : <p className="meta">{samples.isPending ? "Loading saved takes…" : "No original take is stored for this profile."}</p>}
      <button className="control primary" disabled={busy} onClick={() => void run()}>{busy ? "Evaluating…" : "Listen to clone"}</button>
    </div>
    {cloneUrl && <audio controls src={cloneUrl} />}
    {result && <div className="studio-stack">
      <p>Similarity {result.similarity.toFixed(3)} · {result.similarity >= 0.75 ? "Pass" : "Needs another take"}</p>
      <p>Word error {(result.wer * 100).toFixed(1)}% · {result.wer <= 0.1 ? "Pass" : "Needs another take"}</p>
      {Object.entries(result.per_emotion).map(([emotion, stats]) =>
        <p key={emotion} className="meta">{emotion}: loudness variation {stats.rms_std.toFixed(3)}. Pitch was not measured.</p>)}
    </div>}
    {error && <p role="alert" className="failure">{error}</p>}
  </section>;
}
