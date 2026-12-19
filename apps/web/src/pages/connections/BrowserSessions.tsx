import { useEffect, useState } from "react";
import { Badge, Button, EmptyState, ErrorState, LoadingState } from "../../components/ui";

type SessionRow = {
  site: string;
  logged_in: boolean;
  account_label: string | null;
};

type AuditRow = {
  id: string;
  site: string;
  action: string;
  url: string;
  ok: boolean;
  ms: number;
  ts: string | null;
};

const LOGIN_URLS: Record<string, string> = {
  x: "https://x.com/i/flow/login",
  linkedin: "https://www.linkedin.com/login",
  reddit: "https://www.reddit.com/login",
  github: "https://github.com/login",
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return (await response.json()) as T;
}

export function BrowserSessions() {
  const [sessions, setSessions] = useState<SessionRow[] | null>(null);
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loginSite, setLoginSite] = useState<string | null>(null);

  const load = () => {
    Promise.all([api<SessionRow[]>("/browser/sessions"), api<AuditRow[]>("/browser/audit?limit=100")])
      .then(([nextSessions, nextAudit]) => {
        setSessions(nextSessions);
        setAudit(nextAudit);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load browser sessions");
      });
  };

  useEffect(() => {
    let cancelled = false;
    Promise.all([api<SessionRow[]>("/browser/sessions"), api<AuditRow[]>("/browser/audit?limit=100")])
      .then(([nextSessions, nextAudit]) => {
        if (cancelled) return;
        setSessions(nextSessions);
        setAudit(nextAudit);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load browser sessions");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const openLogin = async (site: string) => {
    const url = LOGIN_URLS[site] ?? "https://example.com";
    await api("/browser/open", { method: "POST", body: JSON.stringify({ url }) });
    setLoginSite(site);
  };

  if (error && !sessions) {
    return <ErrorState title="Browser sessions unavailable" detail={error} onRetry={() => void load()} />;
  }
  if (!sessions) return <LoadingState label="Checking browser sessions…" />;

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Browser sessions</h2>
          <p className="text-sm text-zinc-500">Log in through the embedded viewer. Cookies stay in the browser profile.</p>
        </div>
        <Button variant="ghost" onClick={() => void load()}>
          Re-check
        </Button>
      </div>

      {sessions.length === 0 ? (
        <EmptyState title="No sites" detail="The browser control API returned no session rows." />
      ) : (
        <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
          {sessions.map((row) => (
            <li key={row.site} className="flex items-center justify-between gap-3 px-3 py-2">
              <div>
                <p className="text-sm font-medium capitalize text-zinc-100">{row.site}</p>
                <p className="font-mono text-[11px] text-zinc-500">{row.account_label ?? "not signed in"}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge className={row.logged_in ? "border-emerald-700 text-emerald-300" : "border-zinc-700 text-zinc-400"}>
                  {row.logged_in ? "logged in" : "logged out"}
                </Badge>
                <Button onClick={() => void openLogin(row.site)}>Log in</Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {loginSite ? (
        <div className="overflow-hidden rounded-lg border border-zinc-800">
          <div className="flex items-center justify-between border-b border-zinc-800 px-3 py-2">
            <p className="text-sm text-zinc-300">Sign in to {loginSite} in the viewer, then re-check.</p>
            <Button variant="ghost" onClick={() => setLoginSite(null)}>
              Close viewer
            </Button>
          </div>
          <iframe
            title="Browser login viewer"
            src="http://127.0.0.1:6080/vnc.html?autoconnect=1&resize=scale&view_only=0"
            width={1280}
            height={800}
            className="h-[800px] w-full max-w-[1280px] bg-black"
          />
        </div>
      ) : null}

      <div>
        <h3 className="text-sm font-medium text-zinc-200">Audit log</h3>
        {audit.length === 0 ? (
          <p className="mt-2 text-sm text-zinc-500">No browser navigations recorded yet.</p>
        ) : (
          <table className="mt-2 w-full text-left text-xs text-zinc-300">
            <thead className="text-zinc-500">
              <tr>
                <th className="py-1 pr-2">When</th>
                <th className="py-1 pr-2">Site</th>
                <th className="py-1 pr-2">Action</th>
                <th className="py-1 pr-2">URL</th>
                <th className="py-1">OK</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((row) => (
                <tr key={row.id} className="border-t border-zinc-800">
                  <td className="py-1 pr-2 font-mono">{row.ts ?? "—"}</td>
                  <td className="py-1 pr-2">{row.site}</td>
                  <td className="py-1 pr-2">{row.action}</td>
                  <td className="max-w-xs truncate py-1 pr-2 font-mono">{row.url}</td>
                  <td className="py-1">{row.ok ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
