import { useEffect, useState } from "react";
import { Badge, Button, ErrorState, LoadingState } from "../../components/ui";

type Account = {
  platform: string;
  connected: boolean;
  display_name: string;
  expires_at: string | null;
  scopes: string[];
  quota?: { used: number; limit: number };
  reconnect?: boolean;
};

const START: Record<string, string> = {
  youtube: "/api/auth/youtube/start",
  x: "/api/auth/x/start",
  linkedin: "/api/auth/linkedin/start",
};

export function AccountsPanel() {
  const [rows, setRows] = useState<Account[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [igToken, setIgToken] = useState("");

  const load = () => {
    fetch("/api/accounts")
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text());
        return (await response.json()) as Account[];
      })
      .then((next) => {
        setRows(Array.isArray(next) ? next : []);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load accounts"));
  };

  useEffect(() => {
    load();
  }, []);

  if (error) return <ErrorState title="Accounts unavailable" detail={error} onRetry={load} />;
  if (!rows) return <LoadingState label="Loading accounts…" />;

  return (
    <div className="grid gap-3 md:grid-cols-2">
      {rows.map((row) => (
        <article key={row.platform} className="rounded-lg border border-zinc-800 p-3">
          <div className="flex items-center justify-between">
            <h2 className="font-medium capitalize">{row.platform}</h2>
            <Badge className={row.connected ? "border-emerald-800 text-emerald-300" : "border-zinc-700 text-zinc-400"}>
              {row.connected ? "connected" : "disconnected"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-zinc-400">{row.display_name || "Not connected"}</p>
          <p className="text-xs text-zinc-500">Expires: {row.expires_at ?? "—"}</p>
          <p className="mt-1 text-xs text-zinc-500">Scopes: {(row.scopes ?? []).join(", ") || "—"}</p>
          {row.quota ? (
            <p className="mt-1 text-xs text-zinc-400">
              X quota {row.quota.used}/{row.quota.limit} this month
            </p>
          ) : null}
          {row.reconnect ? <p className="text-xs text-amber-300">Reconnect LinkedIn — token is close to expiry.</p> : null}
          <div className="mt-3 flex flex-wrap gap-2">
            {row.platform === "instagram" ? (
              <>
                <input
                  className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-xs"
                  placeholder="Paste IG token"
                  value={igToken}
                  onChange={(event) => setIgToken(event.target.value)}
                />
                <Button
                  onClick={() =>
                    void fetch("/api/auth/instagram/token", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ token: igToken }),
                    }).then(load)
                  }
                >
                  Connect
                </Button>
              </>
            ) : (
              <Button onClick={() => { window.location.href = START[row.platform] ?? "/connections"; }}>
                {row.connected ? "Reconnect" : "Connect"}
              </Button>
            )}
            <Button
              variant="danger"
              onClick={() => void fetch(`/api/accounts/${row.platform}`, { method: "DELETE" }).then(load)}
            >
              Disconnect
            </Button>
          </div>
        </article>
      ))}
    </div>
  );
}
