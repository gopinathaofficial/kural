export type NavItem = {
  key: string;
  label: string;
  path: string;
  icon: string;
  group: "Home" | "Plan" | "Create" | "Publish" | "Settings";
};

export const NAV: NavItem[] = [
  { key: "dashboard", label: "Dashboard", path: "/", icon: "home", group: "Home" },
  { key: "ideas", label: "Ideas", path: "/ideas", icon: "lightbulb", group: "Plan" },
  { key: "research", label: "Research", path: "/research", icon: "search", group: "Plan" },
  { key: "calendar", label: "Calendar", path: "/calendar", icon: "calendar", group: "Plan" },
  { key: "create", label: "Create", path: "/create", icon: "plus", group: "Create" },
  { key: "projects", label: "Projects", path: "/projects", icon: "folder", group: "Create" },
  { key: "editor", label: "Editor", path: "/editor", icon: "film", group: "Create" },
  { key: "autoedit", label: "Auto-Edit", path: "/autoedit", icon: "scissors", group: "Create" },
  { key: "posts", label: "Posts", path: "/posts", icon: "image", group: "Create" },
  { key: "voice", label: "Voice Lab", path: "/voice", icon: "mic", group: "Create" },
  { key: "media", label: "Media", path: "/media", icon: "hard-drive", group: "Create" },
  { key: "queue", label: "Queue", path: "/queue", icon: "list", group: "Publish" },
  { key: "analytics", label: "Analytics", path: "/analytics", icon: "chart", group: "Publish" },
  { key: "inbox", label: "Inbox", path: "/inbox", icon: "inbox", group: "Publish" },
  { key: "brand", label: "Brand", path: "/brand", icon: "palette", group: "Settings" },
  { key: "kb", label: "Knowledge", path: "/kb", icon: "book", group: "Settings" },
  { key: "connections", label: "Connections", path: "/connections", icon: "link", group: "Settings" },
  { key: "settings", label: "Settings", path: "/settings", icon: "settings", group: "Settings" },
];

export const NAV_GROUPS = ["Home", "Plan", "Create", "Publish", "Settings"] as const;
