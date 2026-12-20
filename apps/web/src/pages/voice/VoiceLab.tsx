import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { request } from "../../api/http";
import { studio, type VoiceProfile } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { paths } from "../../nav";
import { EmotionTuner } from "./EmotionTuner";
import { Evaluate } from "./Evaluate";
import { LexiconEditor } from "./LexiconEditor";
import { Recorder } from "./Recorder";

const TABS = ["Samples", "Emotions", "Pronunciation", "Test"] as const;

function lexiconRows(profile: VoiceProfile) {
  return (profile.lexicon ?? [])
    .map(item => typeof item === "string" ? { term: item, spoken: item } : item)
    .filter(item => item.term);
}

export function VoiceLab() {
  const client = useQueryClient();
  const profiles = useQuery(studio.profiles);
  const prompts = useQuery({
    queryKey: ["voice", "prompts"],
    queryFn: async () => {
      const rows = await request("/voice/prompts");
      if (!Array.isArray(rows)) throw new Error("Voice prompts were not a list.");
      return rows as { emotion: string; index: string; text: string }[];
    },
  });
  const ready = useQuery(studio.healthReady);
  const [selected, setSelected] = useState<string | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Samples");
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [options, setOptions] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const rows = profiles.data ?? [];
  const builtIn = rows.filter(profile => profile.engine === "kokoro" || /michael/i.test(profile.name));
  const clones = rows.filter(profile => !builtIn.includes(profile));
  const currentId = selected ?? clones[0]?.id ?? builtIn[0]?.id ?? null;
  const current = rows.find(profile => profile.id === currentId) ?? null;
  const detail = useQuery({ ...studio.profile(currentId ?? ""), enabled: !!currentId });
  const gpuMissing = ready.data && !ready.data.gpu;
  const builtin = detail.data?.builtin ?? (current ? current.engine === "kokoro" || /michael/i.test(current.name) : false);

  async function refresh() {
    await client.invalidateQueries({ queryKey: ["voice"] });
  }

  async function createProfile() {
    setError("");
    try {
      const created = await request("/voice/profiles", {
        method: "POST",
        body: JSON.stringify({
          name, engine: "chatterbox",
          consent: consent ? { name, statement: "This is my own voice and I consent to cloning it locally." } : null,
        }),
      }) as VoiceProfile;
      if (!created?.id) throw new Error("The profile was not created.");
      setCreating(false); setName(""); setConsent(false); setSelected(created.id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the profile.");
    }
  }

  async function patch(body: Record<string, unknown>) {
    if (!current) return;
    setError("");
    try {
      await request(`/voice/profiles/${encodeURIComponent(current.id)}`, { method: "PATCH", body: JSON.stringify(body) });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile changes.");
    }
  }

  async function removeProfile() {
    if (!current) return;
    setError("");
    try {
      const saved = await studio.deleteProfile(current.id);
      if (saved.status !== "deleted" || saved.id !== current.id) {
        throw new Error("Delete was not confirmed. The profile is unchanged.");
      }
      setDeleting(false); setOptions(false); setSelected(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete this profile.");
    }
  }

  const sampleTotal = Object.values(detail.data?.sample_counts ?? current?.sample_counts ?? {}).reduce((sum, n) => sum + n, 0);

  return <section className="work-page studio-stack">
    <PageHeader title="Voice" meta="Local processing" action={
      <button className="control primary" onClick={() => setCreating(true)}>New profile</button>
    } />
    <p className="meta"><Link className="quiet" to={paths.library}>Library</Link> / Voice. Samples stay on this machine.</p>
    {gpuMissing && <p className="notice">
      GPU voice models are unavailable. CPU alternatives: {(ready.data?.cpu_alternatives ?? ["kokoro"]).join(", ")}.
      The selected profile is unchanged.
    </p>}
    {ready.error && <p className="failure">Could not check engine readiness: {ready.error.message}</p>}
    {error && <p role="alert" className="failure">{error}</p>}
    <AsyncPanel query={profiles} name="voice profiles">
      <div className="voice-layout">
        <aside className="studio-stack">
          <h2>Profiles</h2>
          {builtIn.length === 0 && <p className="meta">No built-in male profile is installed.</p>}
          {builtIn.map(profile => <button key={profile.id} className="home-row" aria-pressed={currentId === profile.id}
            onClick={() => setSelected(profile.id)}>
            <span className="row-title">{profile.name}</span><span className="meta">Built-in</span>
          </button>)}
          {clones.map(profile => <button key={profile.id} className="home-row" aria-pressed={currentId === profile.id}
            onClick={() => setSelected(profile.id)}>
            <span className="row-title">{profile.name}</span><span className="meta">Local clone</span>
          </button>)}
          {rows.length === 0 && <p className="notice">Create a consented local profile to record samples.</p>}
        </aside>
        <div className="studio-stack">
          {current ? <>
            <div className="action-row justify-between">
              <div>
                <h2>{current.name}</h2>
                <p className="meta">{current.engine} · {sampleTotal} samples · {current.is_default ? "Default" : "Not default"}</p>
              </div>
              <button className="control" onClick={() => setOptions(true)}>Profile options</button>
            </div>
            <div className="action-row">{TABS.map(item =>
              <button key={item} className="tool-tab" aria-pressed={tab === item} onClick={() => setTab(item)}>{item}</button>)}</div>
            {tab === "Samples" && <Recorder profileId={current.id} prompts={prompts.data ?? []}
              counts={detail.data?.sample_counts ?? current.sample_counts ?? {}} onUploaded={() => void refresh()} />}
            {tab === "Emotions" && <EmotionTuner profileId={current.id} emotionParams={current.emotion_params ?? {}}
              onSave={emotion_params => patch({ emotion_params })} />}
            {tab === "Pronunciation" && <LexiconEditor profileId={current.id} lexicon={lexiconRows(current)}
              onSave={lexicon => patch({ lexicon })} />}
            {tab === "Test" && <Evaluate profileId={current.id} />}
          </> : <p className="meta">Select or create a profile.</p>}
        </div>
      </div>
    </AsyncPanel>
    {creating && <Overlay kind="dialog" title="New voice profile" onClose={() => setCreating(false)}>
      <label>Name<input value={name} onChange={event => setName(event.target.value)} /></label>
      <label className="action-row"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} />
        This is my own voice and I consent to cloning it locally.</label>
      <p className="meta">Recording starts only after you choose Record. Samples are not sent to DeepSeek or analytics.</p>
      {error && <p role="alert" className="failure">{error}</p>}
      <div className="action-row">
        <button className="control" onClick={() => setCreating(false)}>Cancel</button>
        <button className="control primary" disabled={!name.trim() || !consent} onClick={() => void createProfile()}>Create profile</button>
      </div>
    </Overlay>}
    {options && current && <Overlay title="Profile options" onClose={() => setOptions(false)}>
      <p>{current.name}</p>
      <p className="meta">{detail.data?.local_only !== false ? "Samples stay on this machine." : "Local processing"}</p>
      <button className="control" onClick={() => void patch({ is_default: true })}>Set as default</button>
      {builtin
        ? <p className="notice">The built-in profile cannot be deleted.</p>
        : <button className="control" onClick={() => { setOptions(false); setDeleting(true); }}>Delete profile</button>}
    </Overlay>}
    {deleting && current && <Overlay kind="dialog" title="Delete profile?" onClose={() => setDeleting(false)}>
      <p>{current.name} and its local samples will be removed from this machine.</p>
      {(detail.data?.dependents ?? []).length > 0
        ? <>
          <p>These projects still reference this voice:</p>
          {detail.data!.dependents!.map(row =>
            <p key={`${row.project_id}-${row.asset_id ?? "brief"}`} className="meta">
              {row.project_title}{row.asset_title ? ` · ${row.asset_title}` : ""}
            </p>)}
        </>
        : <p className="meta">No dependent projects were reported for this profile.</p>}
      {error && <p role="alert" className="failure">{error}</p>}
      <div className="action-row">
        <button className="control" onClick={() => setDeleting(false)}>Keep profile</button>
        <button className="control primary" onClick={() => void removeProfile()}>Delete profile</button>
      </div>
    </Overlay>}
  </section>;
}
