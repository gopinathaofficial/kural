import "@fontsource-variable/instrument-sans";
import "@fontsource/jetbrains-mono/400.css";
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { RunnerOut } from "../../api/generated";
import { request } from "../../api/http";
import { paths, terminalPath } from "../../nav";
import "./films.css";

const areas = [["Home", paths.home], ["Create", paths.films], ["Library", paths.library], ["Publish", paths.calendar], ["Brain", paths.knowledge]] as const;

export function useRunner() {
  return useQuery({ queryKey: ["runner"], refetchInterval: 10_000, queryFn: async () => await request("/runner") as RunnerOut });
}

export function Frame({ children, tools }: { children: ReactNode; tools?: ReactNode }) {
  const runner = useRunner();
  return <div className="cut">
    <header className="cut-bar">
      <Link to={paths.home} className="cut-name">Kural</Link>
      <nav aria-label="Main">{areas.map(([name, to]) =>
        <Link key={name} to={to} aria-current={name === "Create" ? "page" : undefined}>{name}</Link>)}</nav>
      {tools}
      <span className="cut-ends"><Link to={terminalPath("claude")}>Claude terminal</Link><Link to={terminalPath("cursor")}>Cursor terminal</Link></span>
    </header>
    {runner.data?.online === false && <p role="alert" className="cut-off">
      The runner is off, so Claude and Cursor can't work. In your Ubuntu terminal, run <code>~/kural/scripts/runner.sh start</code></p>}
    <main>{children}</main>
  </div>;
}
