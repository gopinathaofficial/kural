import { useEffect, useState } from "react";

export type Route =
  | { name: "dashboard" }
  | { name: "new" }
  | { name: "run"; id: string }
  | { name: "settings" }
  | { name: "missing" };

export function matchRoute(pathname: string): Route {
  if (pathname === "/") return { name: "dashboard" };
  if (pathname === "/runs/new") return { name: "new" };
  if (pathname === "/settings") return { name: "settings" };
  const run = pathname.match(/^\/runs\/([^/]+)$/);
  if (run) return { name: "run", id: decodeURIComponent(run[1]) };
  return { name: "missing" };
}

export function navigate(to: string): void {
  window.history.pushState({}, "", to);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function usePathname(): string {
  const [path, setPath] = useState(() => window.location.pathname);
  useEffect(() => {
    const sync = () => setPath(window.location.pathname);
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  return path;
}

export function readTab(): string {
  const tab = new URLSearchParams(window.location.search).get("tab");
  return tab && ["live", "research", "script", "video", "publish"].includes(tab) ? tab : "live";
}

export function writeTab(tab: string): void {
  const url = new URL(window.location.href);
  url.searchParams.set("tab", tab);
  window.history.replaceState({}, "", url);
}
