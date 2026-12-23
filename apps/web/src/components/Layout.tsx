import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useEffect, useState } from "react";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation, useMatches } from "react-router";
import { fixturesEnabled } from "../api/client";
import { studio } from "../api/studio";
import { useMedia } from "../lib/router";
import { library, paths, primary } from "../nav";
import { CommandPalette } from "./CommandPalette";
import { CopilotDrawer } from "./CopilotDrawer";
import { Icon } from "./Icon";
import { JobTray } from "./JobTray";
import { Overlay } from "./Studio";

type Panel = "menu" | "activity" | "assistant" | "search";

function useActivityUpdates() {
  const client = useQueryClient();
  useEffect(() => {
    if (fixturesEnabled()) return;
    const stream = new EventSource("/api/jobs/events");
    let timer: number | undefined;
    stream.onmessage = () => {
      if (timer !== undefined) return;
      timer = window.setTimeout(() => {
        timer = undefined;
        for (const key of ["jobs", "projects", "project", "assets", "run", "research"]) {
          void client.invalidateQueries({ queryKey: [key] });
        }
      }, 750);
    };
    return () => { stream.close(); window.clearTimeout(timer); };
  }, [client]);
}

export function Layout() {
  const location = useLocation();
  const mobile = useMedia("(max-width: 767px)");
  const editing = useMatches().some(match => match.handle === "editor");
  const [header, setHeader] = useState<HTMLDivElement | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const compactTools = editing && mobile;
  const settings = useQuery(studio.settings);
  const close = () => setPanel(null);
  const path = `/${location.pathname.split("/")[1]}`;
  const inLibrary = library.some(([key]) => paths[key] === path);
  const active = inLibrary ? paths.library : ["/runs", "/research", "/create", "/posts", "/editor"].includes(path)
    ? paths.projects : path === paths.queue ? paths.calendar : [paths.connections, paths.history].includes(path) ? paths.settings : path;
  useActivityUpdates();
  useEffect(() => {
    const shortcuts = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (!document.querySelector("dialog[open]")) setPanel("search");
      }
    };
    window.addEventListener("keydown", shortcuts);
    return () => window.removeEventListener("keydown", shortcuts);
  }, []);

  const links = <div className="studio-links">
    {!mobile && <div className="studio-wordmark"><Icon name="studio" /><span>Kural Studio</span></div>}
    {compactTools && <>
      <button className="nav-link" onClick={() => setPanel("search")}><Icon name="search" />Search</button>
      <button className="nav-link" onClick={() => setPanel("activity")}><Icon name="activity" />Activity</button>
      <button className="nav-link" onClick={() => setPanel("assistant")}><Icon name="assistant" />Assistant</button>
    </>}
    {[...primary, ["settings", "Settings"] as const].map(([key, label]) =>
      <Link key={key} to={paths[key]} title={label} aria-label={label} onClick={close}
        className={`nav-link ${key === "settings" ? "settings-link" : ""}`}
        aria-current={active === paths[key] ? "page" : undefined}>
        <Icon name={key} /><span>{label}</span>
      </Link>)}
    {settings.data?.brand && <span className="creator">{settings.data.brand}</span>}
  </div>;
  return <div className={`studio-shell${editing ? " editing" : ""}`} data-mode={fixturesEnabled() ? "fixtures" : "live"}>
    <a href="#studio-main" className="skip-link control">Skip to content</a>
    {!mobile && <nav className="studio-sidebar" aria-label="Primary">{links}</nav>}
    <header className="studio-toolbar" aria-label="Studio toolbar">
      {mobile && <nav aria-label="Primary">
        <button className="icon-control" aria-label="Menu" aria-expanded={panel === "menu"} onClick={() => setPanel("menu")}><Icon name="menu" /></button>
        {panel === "menu" && <Overlay title="Kural Studio" kind="menu" onClose={close}>{links}</Overlay>}
      </nav>}
      {editing ? <div className="editor-header-slot" ref={setHeader} /> : <>
        {mobile && <strong className="mobile-title">Kural Studio</strong>}
        <button className="toolbar-search" aria-label={mobile ? "Search projects, ideas and actions" : undefined}
          aria-keyshortcuts="Control+k Meta+k" onClick={() => setPanel("search")}>
          <Icon name="search" /><span>Search projects, ideas and actions…</span><kbd>Ctrl K</kbd>
        </button>
      </>}
      {fixturesEnabled() && <span className="warning">Fixtures</span>}
      {!compactTools && <button className="toolbar-action" aria-label="Activity" title="Activity" onClick={() => setPanel("activity")}>
        <Icon name="activity" /><span>Activity</span>
      </button>}
      {!compactTools && <button className="toolbar-action" aria-label="Assistant" title="Assistant" onClick={() => setPanel("assistant")}>
        <Icon name="assistant" /><span>Assistant</span>
      </button>}
    </header>
    <main id="studio-main" tabIndex={-1} className={editing ? "editor-main" : "studio-main"} data-path={location.pathname}>
      {inLibrary && <div className="section-links mb-6">{library.map(([key, label]) =>
        <NavLink key={key} to={paths[key]}>{label}</NavLink>)}</div>}
      {[paths.settings, paths.connections, paths.history].includes(path) && <div className="section-links mb-6">
        <NavLink to={`${paths.settings}?section=general`}>General</NavLink>
        <NavLink to={paths.brand}>Brand</NavLink>
        <NavLink to={paths.connections}>Connections</NavLink>
        <NavLink to={`${paths.settings}?section=models`}>Local models</NavLink>
        <NavLink to={paths.history}>History</NavLink>
        <NavLink to={`${paths.settings}?section=data`}>Data and backups</NavLink>
      </div>}
      {active === paths.calendar && <div className="section-links mb-6">
        <NavLink to={paths.calendar}>Calendar</NavLink><NavLink to={paths.queue}>Queue</NavLink>
      </div>}
      <Suspense key={location.pathname} fallback={<h1 role="status">Loading workspace…</h1>}>
        <Outlet context={{ header, activity: () => setPanel("activity") }} />
      </Suspense>
    </main>
    {panel === "activity" && <Overlay title="Activity" onClose={close}><JobTray onClose={close} /></Overlay>}
    <CopilotDrawer open={panel === "assistant"} onClose={close} />
    {panel === "search" && <Overlay title="Command palette" kind="dialog" onClose={close}>
      <CommandPalette onClose={close} />
    </Overlay>}
    <ScrollRestoration />
  </div>;
}
