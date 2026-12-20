import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { request } from "../../api/http";
import { studio } from "../../api/studio";
import { AsyncPanel } from "../../components/Studio";
import { formatWhen } from "../../lib/format";

const START: Record<string, string> = {
  youtube: "/api/auth/youtube/start",
  x: "/api/auth/x/start",
  linkedin: "/api/auth/linkedin/start",
};

export function AccountsPanel() {
  const client = useQueryClient();
  const accounts = useQuery(studio.accounts);
  const [igToken, setIgToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function connectInstagram() {
    setBusy(true); setError("");
    try {
      const result = await request("/auth/instagram/token", { method: "POST", body: JSON.stringify({ token: igToken }) }) as { status?: string };
      if (result.status !== "connected") throw new Error("Instagram connection was not confirmed.");
      setIgToken("");
      await client.invalidateQueries({ queryKey: ["accounts"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Instagram was not connected.");
    } finally {
      setBusy(false);
    }
  }

  async function disconnect(platform: string) {
    setError("");
    try {
      await request(`/accounts/${encodeURIComponent(platform)}`, { method: "DELETE" });
      await client.invalidateQueries({ queryKey: ["accounts"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Disconnect failed.");
    }
  }

  return <section className="studio-stack">
    <h2>Accounts</h2>
    <p className="meta">Saved tokens are never shown.</p>
    {error && <p role="alert" className="failure">{error}</p>}
    <AsyncPanel query={accounts} name="accounts">
      {accounts.data?.map(row => <article key={row.platform} className="studio-stack idea-panel">
        <div className="action-row justify-between">
          <h3>{row.platform}</h3>
          <span>{row.connected ? "Connected" : "Not connected"}</span>
        </div>
        <p className="meta">{row.display_name || "No account label"}</p>
        <p className="meta">Expires: {row.expires_at ? formatWhen(row.expires_at) : "Unknown"}</p>
        {row.reconnect && <p className="warning">Reconnect {row.platform}; the token is close to expiry.</p>}
        {row.platform === "instagram" ? <label>Instagram token
          <input type="password" autoComplete="off" value={igToken} onChange={event => setIgToken(event.target.value)} />
        </label> : null}
        <div className="action-row">
          {row.platform === "instagram"
            ? <button className="control primary" disabled={busy || !igToken.trim()} onClick={() => void connectInstagram()}>Connect</button>
            : <a className="control" href={START[row.platform] ?? "/connections"}>{row.connected ? "Reconnect" : "Connect"}</a>}
          <button className="control" disabled={!row.connected} onClick={() => void disconnect(row.platform)}>Disconnect</button>
        </div>
      </article>)}
    </AsyncPanel>
  </section>;
}
