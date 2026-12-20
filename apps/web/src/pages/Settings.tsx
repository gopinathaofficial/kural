import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { getClient } from "../api/client";
import { studio } from "../api/studio";
import { AsyncPanel, PageHeader } from "../components/Studio";
import { formatWhen } from "../lib/format";
import { paths } from "../nav";

const SECTIONS = [
  ["general", "General"], ["brand", "Brand"], ["connections", "Connections"],
  ["models", "Local models"], ["data", "Data and backups"],
] as const;

function flag(value: boolean | null | undefined) {
  if (value === true) return "Ready";
  if (value === false) return "Unavailable";
  return "Unknown";
}

export function Settings() {
  const [params, setParams] = useSearchParams();
  const section = SECTIONS.some(([key]) => key === params.get("section")) ? params.get("section")! : "general";
  const client = useQueryClient();
  const settings = useQuery(studio.settings);
  const ready = useQuery(studio.healthReady);
  const live = useQuery(studio.healthLive);
  const capabilities = useQuery(studio.capabilities);
  const accounts = useQuery(studio.accounts);
  const formats = useQuery(studio.formats);
  const [brand, setBrand] = useState("");
  const [handle, setHandle] = useState("");
  const [voice, setVoice] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const status = settings.data;

  async function saveDefaults(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      await getClient().saveSettings({
        brand: brand || status?.brand || "",
        handle: handle || status?.handle || "",
        voice: voice || status?.voice || "",
      });
      const next = await getClient().getSettings();
      if ((brand && next.brand !== brand) || (handle && next.handle !== handle)) {
        throw new Error("The saved defaults could not be confirmed.");
      }
      setNotice("Defaults saved.");
      void client.invalidateQueries({ queryKey: ["settings"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Defaults were not saved.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="work-page studio-stack">
    <PageHeader title="Settings" meta={capabilities.data?.publish_dry_run === false ? "Live delivery is configured" : "Dry run"} />
    <div className="section-links">{SECTIONS.map(([key, label]) =>
      <button key={key} className="quiet" aria-current={section === key ? "page" : undefined}
        onClick={() => setParams({ section: key })}>{label}</button>)}</div>
    {section === "general" && <>
      <AsyncPanel query={settings} name="settings" />
      <AsyncPanel query={live} name="liveness" />
      <AsyncPanel query={ready} name="readiness" />
      <p>Process {live.data?.status ?? "unknown"} · Ready {ready.data?.status ?? "unknown"}</p>
      <p className="meta">Dry run {ready.data?.publish_dry_run === false ? "off" : "on"}. Database {flag(ready.data?.db)} · Redis {flag(ready.data?.redis)}</p>
      {status && <ul className="studio-stack">
        {([["deepseek", "DeepSeek"], ["searxng", "SearXNG"], ["renderer", "Renderer"]] as const).map(([key, label]) =>
          <li key={key} className="home-row"><span>{label}</span><span>{flag(status[key])}</span></li>)}
      </ul>}
      {formats.data && <p className="meta">Formats: {Object.keys(formats.data.formats ?? {}).join(", ") || "none reported"}</p>}
      <form className="studio-stack" onSubmit={event => void saveDefaults(event)}>
        <h2>Creator defaults</h2>
        <label>Brand<input value={brand || status?.brand || ""} onChange={event => setBrand(event.target.value)} /></label>
        <label>Handle<input value={handle || status?.handle || ""} placeholder="Optional" onChange={event => setHandle(event.target.value)} /></label>
        <label>Voice<input value={voice || status?.voice || ""} onChange={event => setVoice(event.target.value)} /></label>
        <button className="control primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save defaults"}</button>
      </form>
    </>}
    {section === "brand" && <p>Brand identity lives in Library. <Link className="quiet" to={paths.brand}>Open brand and templates</Link></p>}
    {section === "connections" && <>
      <p>Connections never display saved secrets. <Link className="quiet" to={paths.connections}>Open connections</Link></p>
      <AsyncPanel query={accounts} name="accounts">
        {accounts.data?.map(account => <article key={account.platform} className="home-row">
          <span className="row-title">{account.platform}</span>
          <span>{account.connected ? "Connected" : "Not connected"}</span>
          <span className="meta">{account.display_name || "No account label"}{account.expires_at ? ` · expires ${formatWhen(account.expires_at)}` : ""}</span>
        </article>)}
      </AsyncPanel>
    </>}
    {section === "models" && <>
      <AsyncPanel query={ready} name="local models" />
      <p>GPU {flag(ready.data?.gpu)}. GPU required: {ready.data?.gpu_required ? "yes" : "no"}.</p>
      <p className="meta">CPU alternatives: {(ready.data?.cpu_alternatives ?? capabilities.data?.cpu_alternatives ?? []).join(", ") || "none reported"}</p>
      {!ready.data?.gpu && <p className="notice">Local clone synthesis may be unavailable. The selected voice is not switched automatically.</p>}
      <Link className="quiet" to={paths.voice}>Open Voice Lab</Link>
    </>}
    {section === "data" && <>
      <p>Backups and restore run from the repository scripts against isolated volumes. This screen does not start a restore.</p>
      <p className="meta">Use verified logical PostgreSQL backups plus matching media manifests. Do not overwrite a running database from the studio.</p>
    </>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert" className="failure">{error}</p>}
  </section>;
}
