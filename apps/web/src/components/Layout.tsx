import type { ReactNode } from "react";
import { fixturesEnabled } from "../api/client";
import { Link } from "./Link";

const NAV = [
  { to: "/", label: "Dashboard" },
  { to: "/runs/new", label: "New run" },
  { to: "/settings", label: "Settings" },
];

export function Layout({ path, children }: { path: string; children: ReactNode }) {
  const fixtures = fixturesEnabled();
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <header className="border-b border-zinc-800">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <div className="flex items-center gap-6">
            <Link to="/" className="font-semibold tracking-tight text-zinc-50">
              Kural
            </Link>
            <nav className="flex items-center gap-1" aria-label="Primary">
              {NAV.map((item) => {
                const active = item.to === "/" ? path === "/" : path.startsWith(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`rounded-md px-2.5 py-1 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 ${
                      active ? "bg-zinc-800 text-zinc-50" : "text-zinc-400 hover:text-zinc-100"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>
          <div className="flex items-center gap-3 text-xs text-zinc-500">
            {fixtures ? (
              <span className="rounded border border-amber-800 bg-amber-950 px-1.5 py-0.5 font-mono uppercase tracking-wide text-amber-300">
                fixtures
              </span>
            ) : null}
            <span className="hidden sm:inline">Agentic tech-reel studio</span>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
    </div>
  );
}
