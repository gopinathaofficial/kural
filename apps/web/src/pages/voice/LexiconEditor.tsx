import { useState } from "react";

type Row = { term: string; spoken: string };

export function LexiconEditor({
  profileId, lexicon, onSave,
}: {
  profileId: string; lexicon: Row[]; onSave: (rows: Row[]) => Promise<void>;
}) {
  const [rows, setRows] = useState<Row[]>(lexicon.length ? lexicon : [{ term: "", spoken: "" }]);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function preview(term: string) {
    setError("");
    const response = await fetch(`/api/voice/profiles/${profileId}/preview`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: term, emotion: "neutral" }),
    });
    if (!response.ok) {
      setError(await response.text() || "Pronunciation preview failed.");
      return;
    }
    const payload = await response.json() as { url?: string };
    if (!payload.url) { setError("Preview returned no audio."); return; }
    setPreviewUrl(payload.url);
  }

  return <section className="studio-stack">
    {rows.map((row, index) => <div key={index} className="list-filters">
      <label>Term<input aria-label={`Lexicon term ${index + 1}`} value={row.term}
        onChange={event => setRows(prev => prev.map((item, i) => i === index ? { ...item, term: event.target.value } : item))} /></label>
      <label>Spoken form<input aria-label={`Lexicon spoken form ${index + 1}`} value={row.spoken}
        onChange={event => setRows(prev => prev.map((item, i) => i === index ? { ...item, spoken: event.target.value } : item))} /></label>
      <button className="quiet" disabled={!row.term} onClick={() => void preview(row.term)}>Test</button>
    </div>)}
    <div className="action-row">
      <button className="control" onClick={() => setRows(prev => [...prev, { term: "", spoken: "" }])}>Add row</button>
      <button className="control primary" onClick={() => void onSave(rows.filter(row => row.term && row.spoken))}>Save lexicon</button>
    </div>
    {previewUrl && <audio controls src={previewUrl} />}
    {error && <p role="alert" className="failure">{error}</p>}
  </section>;
}
