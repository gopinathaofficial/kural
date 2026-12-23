export const paths = {
  home: "/", ideas: "/ideas", projects: "/projects", library: "/media",
  calendar: "/calendar", inbox: "/inbox", insights: "/analytics", settings: "/settings",
  research: "/research", create: "/create", editor: "/editor", autoedit: "/autoedit",
  posts: "/posts", voice: "/voice", queue: "/queue", brand: "/brand",
  knowledge: "/kb", connections: "/connections", newRun: "/runs/new",
  history: "/history", films: "/films",
};
export const primary = [
  ["home", "Home"], ["films", "Create"], ["ideas", "Ideas"], ["projects", "Projects"], ["library", "Library"],
  ["calendar", "Calendar"], ["inbox", "Inbox"], ["insights", "Insights"],
] as const;
export const library = [
  ["library", "Media"], ["brand", "Templates & brand"], ["voice", "Voice"],
  ["knowledge", "Knowledge"], ["autoedit", "Auto-Edit"],
] as const;
export const commands = [
  ...primary, ...library.slice(1), ["settings", "Settings"], ["connections", "Connections"],
  ["research", "Research history"], ["create", "New project"], ["editor", "Editor"],
  ["history", "History"], ["posts", "Posts"], ["queue", "Queue"], ["newRun", "New run"],
] as const;
export const projectPath = (id: string) => `${paths.projects}/${encodeURIComponent(id)}`;
export const filmPath = (id: string) => `${paths.films}/${encodeURIComponent(id)}`;
export const terminalPath = (who: "claude" | "cursor") => `/terminal/${who}`;
export const draftPath = (id: string) => `${projectPath(id)}/drafts`;
export const reportPath = (run: string, project?: string | null) => project
  ? `${projectPath(project)}/research/${encodeURIComponent(run)}`
  : `/runs/${encodeURIComponent(run)}?tab=research`;
export const assetPath = (asset: { id: string; project_id: string; kind: string }) =>
  `${projectPath(asset.project_id)}/assets/${encodeURIComponent(asset.id)}/edit`;
