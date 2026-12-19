/** Tab helpers kept for RunDetail. Path routing lives in routes.tsx. */

export function readTab(): string {
  const tab = new URLSearchParams(window.location.search).get("tab");
  return tab && ["live", "research", "script", "video", "publish"].includes(tab) ? tab : "live";
}

export function writeTab(tab: string): void {
  const url = new URL(window.location.href);
  url.searchParams.set("tab", tab);
  window.history.replaceState({}, "", url);
}
