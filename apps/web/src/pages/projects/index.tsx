import { useEffect, useState } from "react";
import { Link } from "../../components/Link";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui";

type ProjectRow = {
  id: string;
  title: string;
  status: string;
  asset_count: number;
};

export function Page() {
  const [rows, setRows] = useState<ProjectRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/projects")
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text());
        return (await response.json()) as ProjectRow[];
      })
      .then(setRows)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load projects"));
  }, []);

  if (error) return <ErrorState title="Projects" detail={error} />;
  if (!rows) return <LoadingState />;
  if (!rows.length) {
    return (
      <EmptyState
        title="No projects yet"
        detail="Start from Create to research a topic and generate an asset pack."
        action={
          <Link to="/create" className="text-sm text-sky-400">
            Open Create
          </Link>
        }
      />
    );
  }
  return (
    <section className="space-y-4">
      <h1 className="text-xl font-semibold">Projects</h1>
      <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
        {rows.map((row) => (
          <li key={row.id} className="flex items-center justify-between px-4 py-3">
            <div>
              <Link to={`/projects/${row.id}`} className="font-medium text-zinc-100">
                {row.title}
              </Link>
              <p className="text-xs text-zinc-500">
                {row.status} · {row.asset_count} assets
              </p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
