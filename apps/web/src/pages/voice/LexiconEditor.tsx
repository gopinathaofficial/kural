import { useState } from "react";
import { Button, Input } from "../../components/ui";

type Row = { term: string; spoken: string };

export function LexiconEditor({
  profileId,
  lexicon,
  onSave,
}: {
  profileId: string;
  lexicon: Row[];
  onSave: (rows: Row[]) => Promise<void>;
}) {
  const [rows, setRows] = useState<Row[]>(lexicon.length ? lexicon : [{ term: "", spoken: "" }]);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  async function preview(term: string) {
    const response = await fetch(`/api/voice/profiles/${profileId}/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: term, emotion: "neutral" }),
    });
    const payload = (await response.json()) as { url: string };
    setPreviewUrl(payload.url);
  }

  return (
    <section className="space-y-3 rounded-lg border border-zinc-800 p-4">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-wide text-zinc-500">
            <th className="py-1">Term</th>
            <th>Spoken form</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              <td className="py-1 pr-2">
                <Input
                  aria-label={`Lexicon term ${index + 1}`}
                  value={row.term}
                  onChange={(event) =>
                    setRows((prev) => prev.map((item, i) => (i === index ? { ...item, term: event.target.value } : item)))
                  }
                />
              </td>
              <td className="py-1 pr-2">
                <Input
                  aria-label={`Lexicon spoken form ${index + 1}`}
                  value={row.spoken}
                  onChange={(event) =>
                    setRows((prev) =>
                      prev.map((item, i) => (i === index ? { ...item, spoken: event.target.value } : item)),
                    )
                  }
                />
              </td>
              <td>
                <Button variant="ghost" onClick={() => void preview(row.term)}>
                  Test
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex gap-2">
        <Button variant="ghost" onClick={() => setRows((prev) => [...prev, { term: "", spoken: "" }])}>
          Add row
        </Button>
        <Button onClick={() => void onSave(rows.filter((row) => row.term && row.spoken))}>Save lexicon</Button>
      </div>
      {previewUrl ? <audio controls src={previewUrl} className="w-full" /> : null}
    </section>
  );
}
