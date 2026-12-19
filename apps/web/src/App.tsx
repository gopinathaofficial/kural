import { useEffect, useState } from "react";

type Health = {
  status: string;
  db: boolean;
  redis: boolean;
  searxng: boolean;
  renderer: boolean;
};

const SERVICES = ["db", "redis", "searxng", "renderer"] as const;

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setHealth)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="text-3xl font-bold tracking-tight">Kural</h1>
      <p className="mt-1 text-zinc-400">Agentic tech-reel studio</p>

      <section className="mt-8 rounded-xl border border-zinc-800 p-5">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-400">
          Service health
        </h2>
        {error && <p className="mt-3 text-red-400">API unreachable: {error}</p>}
        {!health && !error && <p className="mt-3 text-zinc-500">Checking…</p>}
        {health && (
          <ul className="mt-3 space-y-1">
            {SERVICES.map((name) => (
              <li key={name} className="flex justify-between">
                <span>{name}</span>
                <span className={health[name] ? "text-emerald-400" : "text-red-400"}>
                  {health[name] ? "ok" : "down"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
