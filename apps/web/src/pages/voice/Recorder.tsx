import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { studio, type VoiceSample } from "../../api/studio";
import { formatWhen } from "../../lib/format";

type Prompt = { emotion: string; index: string; text: string };
type SampleOut = VoiceSample & {
  qa?: { ok?: boolean; reasons?: string[]; score?: number; clipped?: boolean; silence_ratio?: number };
};

const EMOTIONS = ["neutral", "excited", "curious", "serious", "playful", "emphatic"] as const;

export function Recorder({
  profileId, prompts, counts, onUploaded,
}: {
  profileId: string; prompts: Prompt[]; counts: Record<string, number>; onUploaded: () => void;
}) {
  const [emotion, setEmotion] = useState<(typeof EMOTIONS)[number]>("neutral");
  const [promptIndex, setPromptIndex] = useState(0);
  const [level, setLevel] = useState(0);
  const [recording, setRecording] = useState(false);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [qa, setQa] = useState<SampleOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [denied, setDenied] = useState(false);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stopTimer = useRef<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const audioUrl = blob ? URL.createObjectURL(blob) : null;
  const emotionPrompts = prompts.filter(item => item.emotion === emotion);
  const prompt = emotionPrompts[promptIndex] ?? emotionPrompts[0];
  const samples = useQuery(studio.samples(profileId, emotion));

  useEffect(() => () => { if (audioUrl) URL.revokeObjectURL(audioUrl); }, [audioUrl]);

  async function start() {
    setError(null); setBlob(null); setQa(null); setDenied(false);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
      const audioCtx = new AudioContext();
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 2048;
      source.connect(analyser);
      const data = new Uint8Array(analyser.fftSize);
      const tick = () => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (const value of data) {
          const centered = (value - 128) / 128;
          sum += centered * centered;
        }
        setLevel(Math.sqrt(sum / data.length));
        if (mediaRef.current?.state === "recording") requestAnimationFrame(tick);
      };
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });
      chunks.current = [];
      recorder.ondataavailable = event => { if (event.data.size) chunks.current.push(event.data); };
      recorder.onstop = () => {
        stream.getTracks().forEach(track => track.stop());
        void audioCtx.close();
        setBlob(new Blob(chunks.current, { type: "audio/webm" }));
        setRecording(false);
      };
      mediaRef.current = recorder;
      recorder.start();
      setRecording(true);
      requestAnimationFrame(tick);
      stopTimer.current = window.setTimeout(() => recorder.stop(), 20000);
    } catch (err) {
      const deniedMic = err instanceof DOMException && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError");
      setDenied(deniedMic);
      setError(deniedMic
        ? "Microphone permission was denied. Import a recording instead, or allow the microphone in the browser site settings and try Record again."
        : err instanceof Error ? err.message : "Recording could not start.");
    }
  }

  function stop() {
    if (stopTimer.current) window.clearTimeout(stopTimer.current);
    mediaRef.current?.stop();
  }

  async function upload(file: Blob, filename: string) {
    const form = new FormData();
    form.append("file", file, filename);
    form.append("emotion", emotion);
    form.append("prompt_text", prompt?.text ?? "");
    const response = await fetch(`/api/voice/profiles/${profileId}/samples`, { method: "POST", body: form });
    if (!response.ok) {
      setError(await response.text() || "The sample was not saved.");
      return;
    }
    const body = await response.json() as SampleOut;
    if (!body.id) {
      setError("The sample upload did not return a record.");
      return;
    }
    setQa(body);
    onUploaded();
    void samples.refetch();
  }

  return <section className="studio-stack">
    <div className="action-row">{EMOTIONS.map(item =>
      <button key={item} className="tool-tab" aria-pressed={emotion === item} onClick={() => { setEmotion(item); setPromptIndex(0); }}>
        {item} · {counts[item] ?? 0} saved
      </button>)}</div>
    <p className="reading">{prompt?.text ?? "No guided prompt is available for this emotion."}</p>
    <p className="meta">Input level {Math.round(Math.min(100, level * 180))}%. This is loudness, not pitch.</p>
    <div className="level-meter" aria-hidden="true"><span style={{ width: `${Math.min(100, level * 180)}%` }} /></div>
    <div className="action-row">
      {!recording ? <button className="control primary" onClick={() => void start()}>Record</button>
        : <button className="control" onClick={stop}>Stop</button>}
      <button className="control" onClick={() => fileRef.current?.click()}>Import recording</button>
      <button className="quiet" onClick={() => setPromptIndex(value => (value + 1) % Math.max(1, emotionPrompts.length))}>Next prompt</button>
      <button className="control" disabled={!blob} onClick={() => blob && void upload(blob, "clip.webm")}>Save take</button>
    </div>
    <input ref={fileRef} className="sr-only" type="file" accept="audio/*" onChange={event => {
      const file = event.target.files?.[0];
      if (file) { setBlob(file); setError(null); }
    }} />
    {audioUrl && <audio controls src={audioUrl} />}
    {qa && <p className={qa.qa?.ok ? "verified" : "warning"}>
      Take saved. {qa.qa?.ok ? "Quality checks passed." : `Needs another take: ${(qa.qa?.reasons ?? []).join(", ") || "quality check failed"}.`}
      {qa.qa?.clipped ? " Clipping detected." : ""}
      {typeof qa.qa?.silence_ratio === "number" ? ` Silence ${Math.round(qa.qa.silence_ratio * 100)}%.` : ""}
      {typeof qa.snr_db === "number" ? ` Noise margin ${qa.snr_db.toFixed(1)} dB.` : ""}
    </p>}
    <section className="studio-stack">
      <h3>Saved takes</h3>
      {samples.isPending && <p role="status">Loading saved takes…</p>}
      {samples.error && <p role="alert" className="failure">{samples.error.message}</p>}
      {samples.data?.length === 0 && <p className="meta">No {emotion} takes are stored for this profile.</p>}
      {samples.data?.map(sample => <article key={sample.id} className="home-row">
        <div>
          <p className="row-title">{sample.prompt_text || `${sample.emotion} take`}</p>
          <p className="meta">{sample.emotion} · {sample.duration_s != null ? `${sample.duration_s.toFixed(1)}s` : "Duration unavailable"}
            {sample.created_at ? ` · ${formatWhen(sample.created_at)}` : ""} · Local only</p>
        </div>
        <audio controls src={sample.url} preload="none" />
      </article>)}
    </section>
    {denied && <p className="notice">Use Import recording, or restore microphone access in the browser and choose Record again.</p>}
    {error && <p role="alert" className="failure">{error}</p>}
  </section>;
}
