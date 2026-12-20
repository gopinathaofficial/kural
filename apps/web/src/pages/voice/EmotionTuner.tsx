import { useState } from "react";

const EMOTIONS = ["neutral", "excited", "curious", "serious", "playful", "emphatic"] as const;
type Params = { exaggeration: number; cfg_weight: number; temperature: number; speed: number };
const LABELS: Record<keyof Params, string> = {
  exaggeration: "Expression", cfg_weight: "Guidance", temperature: "Variation", speed: "Speed",
};

export function EmotionTuner({
  profileId, emotionParams, onSave,
}: {
  profileId: string; emotionParams: Record<string, Params>;
  onSave: (next: Record<string, Params>) => Promise<void>;
}) {
  const [emotion, setEmotion] = useState<(typeof EMOTIONS)[number]>("neutral");
  const [draft, setDraft] = useState<Record<string, Params>>(emotionParams);
  const [text, setText] = useState("A Redis key can expire after its TTL.");
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState("");
  const params = draft[emotion] ?? { exaggeration: 0.45, cfg_weight: 0.5, temperature: 0.7, speed: 1 };

  function update(key: keyof Params, value: number) {
    setDraft(prev => ({ ...prev, [emotion]: { ...params, [key]: value } }));
  }

  async function preview() {
    setError("");
    const response = await fetch(`/api/voice/profiles/${profileId}/preview`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, emotion, params }),
    });
    if (!response.ok) {
      setError(await response.text() || "Audition failed. The selected voice was not changed.");
      return;
    }
    const payload = await response.json() as { url?: string };
    if (!payload.url) {
      setError("Audition returned no audio URL.");
      return;
    }
    setUrl(payload.url);
  }

  return <section className="studio-stack">
    <p className="meta">Sample-driven emotion uses recorded takes. The controls below tune synthesis; they do not replace missing samples.</p>
    <div className="action-row">{EMOTIONS.map(item =>
      <button key={item} className="tool-tab" aria-pressed={emotion === item} onClick={() => setEmotion(item)}>{item}</button>)}</div>
    {(Object.keys(LABELS) as (keyof Params)[]).map(key =>
      <label key={key}>{LABELS[key]} {params[key].toFixed(2)}
        <input type="range" min={key === "speed" ? 0.8 : 0} max={key === "speed" ? 1.3 : 1} step={0.01}
          value={params[key]} onChange={event => update(key, Number(event.target.value))} />
      </label>)}
    <label>Test sentence<input value={text} onChange={event => setText(event.target.value)} /></label>
    <div className="action-row">
      <button className="control" onClick={() => void preview()}>Listen to clone</button>
      <button className="control primary" onClick={() => void onSave(draft)}>Save preset</button>
    </div>
    {url && <audio controls src={url} />}
    {error && <p role="alert" className="failure">{error}</p>}
  </section>;
}
