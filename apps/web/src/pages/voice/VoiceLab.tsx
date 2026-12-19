import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Field, Input } from "../../components/ui";
import { EmotionTuner } from "./EmotionTuner";
import { Evaluate } from "./Evaluate";
import { LexiconEditor } from "./LexiconEditor";
import { Recorder } from "./Recorder";

type Profile = {
  id: string;
  name: string;
  engine: string;
  is_default: boolean;
  sample_counts: Record<string, number>;
  emotion_params: Record<string, { exaggeration: number; cfg_weight: number; temperature: number; speed: number }>;
  lexicon: Array<{ term: string; spoken: string } | string>;
};

type Prompt = { emotion: string; index: string; text: string };

export function VoiceLab() {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const profilesQuery = useQuery({
    queryKey: ["voice-profiles"],
    queryFn: async () => {
      const payload: unknown = await (await fetch("/api/voice/profiles")).json();
      return Array.isArray(payload) ? (payload as Profile[]) : [];
    },
  });
  const promptsQuery = useQuery({
    queryKey: ["voice-prompts"],
    queryFn: async () => {
      const payload: unknown = await (await fetch("/api/voice/prompts")).json();
      return Array.isArray(payload) ? (payload as Prompt[]) : [];
    },
  });
  const profiles = Array.isArray(profilesQuery.data) ? profilesQuery.data : [];
  const prompts = Array.isArray(promptsQuery.data) ? promptsQuery.data : [];

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["voice-profiles"] });
  }

  const currentId = selected ?? profiles[0]?.id ?? null;
  const current = profiles.find((profile) => profile.id === currentId) ?? null;
  const lexiconRows = (current?.lexicon ?? [])
    .map((item) => (typeof item === "string" ? { term: item, spoken: item } : item))
    .filter((item) => item.term);

  async function createProfile() {
    setError(null);
    const response = await fetch("/api/voice/profiles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        engine: "chatterbox",
        consent: consent
          ? { name, statement: "This is my own voice and I consent to cloning it locally." }
          : null,
      }),
    });
    if (!response.ok) {
      setError(await response.text());
      return;
    }
    setCreating(false);
    setName("");
    setConsent(false);
    await refresh();
  }

  async function patch(body: Record<string, unknown>) {
    if (!current) return;
    await fetch(`/api/voice/profiles/${current.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    await refresh();
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
      <aside className="space-y-2 rounded-lg border border-zinc-800 p-3">
        <div className="flex items-center justify-between">
          <h1 className="text-sm font-semibold text-zinc-100">Voice Lab</h1>
          <Button onClick={() => setCreating(true)}>New profile</Button>
        </div>
        {profiles.map((profile) => (
          <button
            key={profile.id}
            type="button"
            onClick={() => setSelected(profile.id)}
            className={`flex w-full items-center justify-between rounded-md px-2 py-2 text-left text-sm ${
              currentId === profile.id ? "bg-zinc-800 text-white" : "text-zinc-300 hover:bg-zinc-900"
            }`}
          >
            <span>{profile.name}</span>
            {profile.is_default ? <span title="Default">★</span> : null}
          </button>
        ))}
      </aside>
      <div className="space-y-4">
        {current ? (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg text-zinc-100">{current.name}</h2>
              <span className="text-xs text-zinc-500">{current.engine}</span>
              <Button variant="ghost" onClick={() => void patch({ is_default: true })}>
                Set as default
              </Button>
            </div>
            <Recorder
              profileId={current.id}
              prompts={prompts}
              counts={current.sample_counts ?? {}}
              onUploaded={() => void refresh()}
            />
            <EmotionTuner
              profileId={current.id}
              emotionParams={current.emotion_params ?? {}}
              onSave={(emotion_params) => patch({ emotion_params })}
            />
            <LexiconEditor
              profileId={current.id}
              lexicon={lexiconRows}
              onSave={(lexicon) => patch({ lexicon })}
            />
            <Evaluate profileId={current.id} />
          </>
        ) : (
          <p className="text-sm text-zinc-500">Create a profile to start recording.</p>
        )}
      </div>
      {creating ? (
        <div className="fixed inset-0 z-20 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-md space-y-3 rounded-lg border border-zinc-700 bg-zinc-950 p-4">
            <h3 className="text-sm font-semibold text-zinc-100">New voice profile</h3>
            <Field label="Name" htmlFor="voice-name">
              <Input id="voice-name" value={name} onChange={(event) => setName(event.target.value)} />
            </Field>
            <label className="flex items-start gap-2 text-sm text-zinc-300">
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
              This is my own voice and I consent to cloning it locally.
            </label>
            {error ? <p className="text-sm text-red-300">{error}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setCreating(false)}>
                Cancel
              </Button>
              <Button disabled={!name.trim() || !consent} onClick={() => void createProfile()}>
                Create
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
