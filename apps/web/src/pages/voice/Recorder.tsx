import { useEffect, useRef, useState } from "react";
import { Badge, Button } from "../../components/ui";

type Prompt = { emotion: string; index: string; text: string };
type SampleOut = { qa?: { ok?: boolean; reasons?: string[]; score?: number } };

const EMOTIONS = ["neutral", "excited", "curious", "serious", "playful", "emphatic"] as const;

export function Recorder({
  profileId,
  prompts,
  counts,
  onUploaded,
}: {
  profileId: string;
  prompts: Prompt[];
  counts: Record<string, number>;
  onUploaded: () => void;
}) {
  const [emotion, setEmotion] = useState<(typeof EMOTIONS)[number]>("neutral");
  const [promptIndex, setPromptIndex] = useState(0);
  const [level, setLevel] = useState(0);
  const [countdown, setCountdown] = useState<number | null>(null);
  const [recording, setRecording] = useState(false);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [qa, setQa] = useState<SampleOut["qa"] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stopTimer = useRef<number | null>(null);
  const audioUrl = blob ? URL.createObjectURL(blob) : null;

  const emotionPrompts = prompts.filter((item) => item.emotion === emotion);
  const prompt = emotionPrompts[promptIndex] ?? emotionPrompts[0];

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  async function start() {
    setError(null);
    setBlob(null);
    setQa(null);
    setCountdown(3);
    for (const n of [3, 2, 1]) {
      setCountdown(n);
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    setCountdown(null);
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
    recorder.ondataavailable = (event) => {
      if (event.data.size) chunks.current.push(event.data);
    };
    recorder.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      void audioCtx.close();
      setBlob(new Blob(chunks.current, { type: "audio/webm" }));
      setRecording(false);
    };
    mediaRef.current = recorder;
    recorder.start();
    setRecording(true);
    requestAnimationFrame(tick);
    stopTimer.current = window.setTimeout(() => recorder.stop(), 20000);
  }

  function stop() {
    if (stopTimer.current) window.clearTimeout(stopTimer.current);
    mediaRef.current?.stop();
  }

  async function upload() {
    if (!blob || !prompt) return;
    const form = new FormData();
    form.append("file", blob, "clip.webm");
    form.append("emotion", emotion);
    form.append("prompt_text", prompt.text);
    const response = await fetch(`/api/voice/profiles/${profileId}/samples`, { method: "POST", body: form });
    if (!response.ok) {
      setError(await response.text());
      return;
    }
    const body = (await response.json()) as SampleOut;
    setQa(body.qa ?? null);
    onUploaded();
  }

  return (
    <section className="space-y-4 rounded-lg border border-zinc-800 p-4">
      <div className="flex flex-wrap gap-2">
        {EMOTIONS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setEmotion(item);
              setPromptIndex(0);
            }}
            className={`rounded-md px-2 py-1 text-xs ${emotion === item ? "bg-sky-500 text-zinc-950" : "bg-zinc-900 text-zinc-300"}`}
          >
            {item} {counts[item] ?? 0}/3
          </button>
        ))}
      </div>
      <p className="text-2xl font-medium leading-snug text-zinc-100">{prompt?.text ?? "No prompt"}</p>
      <div className="h-2 overflow-hidden rounded bg-zinc-800">
        <div className="h-full bg-emerald-400" style={{ width: `${Math.min(100, level * 180)}%` }} />
      </div>
      {countdown !== null ? <p className="text-4xl font-semibold text-sky-300">{countdown}</p> : null}
      <div className="flex flex-wrap gap-2">
        {!recording ? (
          <Button onClick={() => void start()}>Record</Button>
        ) : (
          <Button variant="danger" onClick={stop}>
            Stop
          </Button>
        )}
        <Button variant="ghost" onClick={() => setPromptIndex((value) => (value + 1) % Math.max(1, emotionPrompts.length))}>
          Next prompt
        </Button>
        <Button variant="ghost" disabled={!blob} onClick={() => void upload()}>
          Upload
        </Button>
      </div>
      {audioUrl ? <audio controls src={audioUrl} className="w-full" /> : null}
      {qa ? (
        <Badge className={qa.ok ? "border-emerald-700 text-emerald-300" : "border-amber-700 text-amber-300"}>
          QA {qa.ok ? "pass" : "fail"} {qa.reasons?.join(", ")}
        </Badge>
      ) : null}
      {error ? <p className="text-sm text-red-300">{error}</p> : null}
    </section>
  );
}
