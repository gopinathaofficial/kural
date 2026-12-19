import { useState } from "react";
import { Button, Field, Input } from "../../components/ui";

const EMOTIONS = ["neutral", "excited", "curious", "serious", "playful", "emphatic"] as const;
type Params = { exaggeration: number; cfg_weight: number; temperature: number; speed: number };

export function EmotionTuner({
  profileId,
  emotionParams,
  onSave,
}: {
  profileId: string;
  emotionParams: Record<string, Params>;
  onSave: (next: Record<string, Params>) => Promise<void>;
}) {
  const [emotion, setEmotion] = useState<(typeof EMOTIONS)[number]>("neutral");
  const [draft, setDraft] = useState<Record<string, Params>>(emotionParams);
  const [text, setText] = useState("A hash map stores keys and values in constant time.");
  const [currentUrl, setCurrentUrl] = useState<string | null>(null);
  const [savedUrl, setSavedUrl] = useState<string | null>(null);
  const params = draft[emotion] ?? { exaggeration: 0.45, cfg_weight: 0.5, temperature: 0.7, speed: 1 };

  function update(key: keyof Params, value: number) {
    setDraft((prev) => ({ ...prev, [emotion]: { ...params, [key]: value } }));
  }

  async function preview(which: "current" | "saved") {
    const body = {
      text,
      emotion,
      params: which === "current" ? params : emotionParams[emotion],
    };
    const response = await fetch(`/api/voice/profiles/${profileId}/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = (await response.json()) as { url: string };
    if (which === "current") setCurrentUrl(payload.url);
    else setSavedUrl(payload.url);
  }

  return (
    <section className="space-y-3 rounded-lg border border-zinc-800 p-4">
      <div className="flex flex-wrap gap-2">
        {EMOTIONS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setEmotion(item)}
            className={`rounded-md px-2 py-1 text-xs ${emotion === item ? "bg-sky-500 text-zinc-950" : "bg-zinc-900 text-zinc-300"}`}
          >
            {item}
          </button>
        ))}
      </div>
      {(["exaggeration", "cfg_weight", "temperature", "speed"] as const).map((key) => (
        <label key={key} className="block text-xs text-zinc-400">
          {key} {params[key].toFixed(2)}
          <input
            type="range"
            min={key === "speed" ? 0.8 : 0}
            max={key === "speed" ? 1.3 : 1}
            step={0.01}
            value={params[key]}
            onChange={(event) => update(key, Number(event.target.value))}
            className="w-full"
          />
        </label>
      ))}
      <Field label="Test text" htmlFor="emotion-text">
        <Input id="emotion-text" value={text} onChange={(event) => setText(event.target.value)} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => void preview("current")}>Preview current</Button>
        <Button variant="ghost" onClick={() => void preview("saved")}>
          Preview saved
        </Button>
        <Button variant="ghost" onClick={() => void onSave(draft)}>
          Save
        </Button>
      </div>
      {currentUrl ? <audio controls src={currentUrl} className="w-full" /> : null}
      {savedUrl ? <audio controls src={savedUrl} className="w-full" /> : null}
    </section>
  );
}
