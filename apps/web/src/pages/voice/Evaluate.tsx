import { useState } from "react";
import { Badge, Button } from "../../components/ui";

type EvalResult = {
  similarity: number;
  wer: number;
  per_emotion: Record<string, { pitch_std: number; rms_std: number }>;
};

export function Evaluate({ profileId }: { profileId: string }) {
  const [result, setResult] = useState<EvalResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true);
    try {
      const response = await fetch(`/api/voice/profiles/${profileId}/evaluate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      setResult((await response.json()) as EvalResult);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-3 rounded-lg border border-zinc-800 p-4">
      <Button disabled={busy} onClick={() => void run()}>
        {busy ? "Evaluating…" : "Evaluate profile"}
      </Button>
      {result ? (
        <div className="space-y-2 text-sm text-zinc-200">
          <p>
            Similarity {result.similarity.toFixed(3)}{" "}
            <Badge className={result.similarity >= 0.75 ? "border-emerald-700 text-emerald-300" : "border-amber-700 text-amber-300"}>
              {result.similarity >= 0.75 ? "pass" : "fail"}
            </Badge>
          </p>
          <p>
            WER {(result.wer * 100).toFixed(1)}%{" "}
            <Badge className={result.wer <= 0.1 ? "border-emerald-700 text-emerald-300" : "border-amber-700 text-amber-300"}>
              {result.wer <= 0.1 ? "pass" : "fail"}
            </Badge>
          </p>
        </div>
      ) : null}
    </section>
  );
}
