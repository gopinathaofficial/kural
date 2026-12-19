import { useEffect, useMemo, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router";
import { fixturesEnabled } from "../api/client";
import { NAV, NAV_GROUPS } from "../nav";
import { CommandPalette } from "./CommandPalette";
import { CopilotDrawer } from "./CopilotDrawer";
import { JobTray } from "./JobTray";

export function Layout({ children }: { children: ReactNode }) {
  const location = useLocation();
  const fixtures = fixturesEnabled();
  const [collapsed, setCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [jobsOpen, setJobsOpen] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const [copilotOpen, setCopilotOpen] = useState(false);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const grouped = useMemo(
    () => NAV_GROUPS.map((group) => ({ group, items: NAV.filter((item) => item.group === group) })),
    [],
  );

  return (
    <div className="flex min-h-screen bg-zinc-950 text-zinc-100">
      <aside className={`flex shrink-0 flex-col border-r border-zinc-800 ${collapsed ? "w-16" : "w-56"}`}>
        <div className="flex items-center justify-between px-3 py-3">
          {!collapsed ? <span className="font-semibold tracking-tight">Kural Studio</span> : <span>K</span>}
          <button
            type="button"
            className="text-xs text-zinc-500"
            onClick={() => setCollapsed((value) => !value)}
            aria-label="Toggle navigation"
          >
            {collapsed ? "»" : "«"}
          </button>
        </div>
        <nav className="flex-1 space-y-4 overflow-auto px-2 pb-4" aria-label="Primary">
          {grouped.map(({ group, items }) => (
            <div key={group}>
              {!collapsed ? <p className="px-2 pb-1 text-[10px] uppercase tracking-wide text-zinc-500">{group}</p> : null}
              <div className="space-y-0.5">
                {items.map((item) => (
                  <NavLink
                    key={item.key}
                    to={item.path}
                    end={item.path === "/"}
                    className={({ isActive }) =>
                      `block rounded-md px-2 py-1.5 text-sm ${
                        isActive ? "bg-zinc-800 text-zinc-50" : "text-zinc-400 hover:text-zinc-100"
                      }`
                    }
                    title={item.label}
                  >
                    {collapsed ? item.label.slice(0, 1) : item.label}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="relative flex items-center gap-3 border-b border-zinc-800 px-4 py-2">
          <button
            type="button"
            className="flex-1 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-left text-sm text-zinc-500"
            onClick={() => setPaletteOpen(true)}
          >
            Search or jump… <span className="float-right font-mono text-xs">Ctrl+K</span>
          </button>
          {fixtures ? (
            <span className="rounded border border-amber-800 bg-amber-950 px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide text-amber-300">
              fixtures
            </span>
          ) : null}
          <button type="button" className="text-sm text-zinc-400" onClick={() => setNotesOpen((value) => !value)}>
            Notifications
          </button>
          <div className="relative">
            <button type="button" className="text-sm text-zinc-400" onClick={() => setJobsOpen((value) => !value)}>
              Jobs
            </button>
            <JobTray open={jobsOpen} onClose={() => setJobsOpen(false)} />
          </div>
          <button type="button" className="text-sm text-zinc-400" onClick={() => setCopilotOpen((value) => !value)}>
            Copilot
          </button>
          {notesOpen ? (
            <div className="absolute right-24 top-10 z-30 w-72 rounded-lg border border-zinc-800 bg-zinc-950 p-3 text-sm text-zinc-500 shadow-xl">
              No notifications.
            </div>
          ) : null}
        </header>
        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 overflow-auto px-4 py-6" data-path={location.pathname}>
            {children}
          </main>
          <CopilotDrawer open={copilotOpen} onClose={() => setCopilotOpen(false)} />
        </div>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  );
}
