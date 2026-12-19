import { useEffect, useState, type FormEvent } from "react";
import { getClient } from "../api/client";
import { ApiError, type SettingsStatus } from "../api/types";
import { Button, ErrorState, Field, Input, LoadingState } from "../components/ui";

const SERVICES: Array<{ key: keyof Pick<SettingsStatus, "deepseek" | "searxng" | "renderer" | "youtube" | "instagram">; label: string }> = [
  { key: "deepseek", label: "DeepSeek" },
  { key: "searxng", label: "SearXNG" },
  { key: "renderer", label: "Renderer" },
  { key: "youtube", label: "YouTube" },
  { key: "instagram", label: "Instagram" },
];

function flagLabel(value: boolean | null): { text: string; className: string } {
  if (value === true) return { text: "ok", className: "text-emerald-300" };
  if (value === false) return { text: "down", className: "text-red-300" };
  return { text: "unknown", className: "text-zinc-500" };
}

export function Settings() {
  const [status, setStatus] = useState<SettingsStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [brand, setBrand] = useState("");
  const [handle, setHandle] = useState("");
  const [voice, setVoice] = useState("");
  const [token, setToken] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [saveNote, setSaveNote] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  const applyStatus = (next: SettingsStatus) => {
    setStatus(next);
    setBrand(next.brand ?? "");
    setHandle(next.handle ?? "");
    setVoice(next.voice ?? "");
  };

  useEffect(() => {
    let cancelled = false;
    getClient()
      .getSettings()
      .then((next) => {
        if (cancelled) return;
        applyStatus(next);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load settings");
      });
    return () => {
      cancelled = true;
    };
  }, [reload]);

  const saveDefaults = async (event: FormEvent) => {
    event.preventDefault();
    setBusy("defaults");
    setSaveNote(null);
    setNotice(null);
    try {
      await getClient().saveSettings({ brand, handle, voice });
      setNotice("Defaults saved");
      applyStatus(await getClient().getSettings());
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setSaveNote("PATCH /api/settings is not available on this API. Defaults were not saved.");
      } else {
        setSaveNote(err instanceof Error ? err.message : "Could not save defaults");
      }
    } finally {
      setBusy(null);
    }
  };

  const saveToken = async (event: FormEvent) => {
    event.preventDefault();
    setBusy("token");
    setNotice(null);
    try {
      await getClient().saveInstagramToken(token);
      setToken("");
      setNotice("Instagram token saved");
      applyStatus(await getClient().getSettings());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save Instagram token");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-zinc-500">Service health, social connections, and reel defaults.</p>
      </div>

      {error && !status ? <ErrorState title="Could not load settings" detail={error} onRetry={() => setReload((value) => value + 1)} /> : null}
      {!status && !error ? <LoadingState label="Loading settings…" /> : null}

      {status ? (
        <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
          {SERVICES.map((service) => {
            const flag = flagLabel(status[service.key]);
            return (
              <li key={service.key} className="flex items-center justify-between px-3 py-2 text-sm">
                <span>{service.label}</span>
                <span className={`font-mono text-xs uppercase ${flag.className}`}>{flag.text}</span>
              </li>
            );
          })}
        </ul>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <a
          href={getClient().youtubeStartUrl}
          className="inline-flex items-center rounded-md bg-sky-500 px-3 py-1.5 text-sm font-medium text-zinc-950 hover:bg-sky-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          Connect YouTube
        </a>
      </div>

      <form className="space-y-3 rounded-lg border border-zinc-800 p-3" onSubmit={(event) => void saveToken(event)}>
        <Field label="Instagram token" htmlFor="ig-token" hint="Paste a long-lived Graph API token.">
          <Input
            id="ig-token"
            type="password"
            autoComplete="off"
            value={token}
            onChange={(event) => setToken(event.target.value)}
          />
        </Field>
        <Button type="submit" disabled={busy !== null || !token.trim()}>
          {busy === "token" ? "Saving…" : "Save Instagram token"}
        </Button>
      </form>

      <form className="space-y-3 rounded-lg border border-zinc-800 p-3" onSubmit={(event) => void saveDefaults(event)}>
        <h2 className="text-sm font-medium">Brand defaults</h2>
        {status && !status.brand && !status.handle && !status.voice ? (
          <p className="text-xs text-zinc-500">Status payload did not include brand, handle, or voice. Saving uses PATCH /api/settings.</p>
        ) : null}
        <Field label="Brand" htmlFor="brand">
          <Input id="brand" value={brand} onChange={(event) => setBrand(event.target.value)} />
        </Field>
        <Field label="Handle" htmlFor="handle">
          <Input id="handle" value={handle} onChange={(event) => setHandle(event.target.value)} />
        </Field>
        <Field label="Voice" htmlFor="voice">
          <Input id="voice" value={voice} onChange={(event) => setVoice(event.target.value)} />
        </Field>
        {saveNote ? <p className="text-sm text-amber-300">{saveNote}</p> : null}
        <Button type="submit" variant="ghost" disabled={busy !== null}>
          {busy === "defaults" ? "Saving…" : "Save defaults"}
        </Button>
      </form>

      {notice ? <p className="text-sm text-emerald-300">{notice}</p> : null}
      {error && status ? <p className="text-sm text-red-400">{error}</p> : null}
    </section>
  );
}
