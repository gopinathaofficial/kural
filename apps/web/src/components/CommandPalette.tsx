import { Command } from "cmdk";
import { useNavigate } from "react-router";
import { NAV } from "../nav";

const ACTIONS = [
  { key: "new-idea", label: "New idea", path: "/ideas" },
  { key: "new-project", label: "New project", path: "/projects" },
  { key: "record-voice", label: "Record voice", path: "/voice" },
  { key: "upload-footage", label: "Upload footage", path: "/media" },
];

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const navigate = useNavigate();
  if (!open) return null;

  const go = (path: string) => {
    onOpenChange(false);
    void navigate(path);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 p-4" onClick={() => onOpenChange(false)}>
      <Command
        className="mx-auto mt-24 max-w-lg overflow-hidden rounded-lg border border-zinc-800 bg-zinc-950 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
        label="Command palette"
      >
        <Command.Input
          autoFocus
          placeholder="Search pages and actions…"
          className="w-full border-b border-zinc-800 bg-transparent px-3 py-2 text-sm outline-none"
        />
        <Command.List className="max-h-80 overflow-auto p-2">
          <Command.Empty className="px-2 py-4 text-sm text-zinc-500">No matches.</Command.Empty>
          <Command.Group heading="Navigate" className="text-xs text-zinc-500">
            {NAV.map((item) => (
              <Command.Item
                key={item.key}
                value={`${item.label} ${item.path}`}
                onSelect={() => go(item.path)}
                className="cursor-pointer rounded px-2 py-1.5 text-sm text-zinc-100 aria-selected:bg-zinc-800"
              >
                {item.label}
              </Command.Item>
            ))}
          </Command.Group>
          <Command.Group heading="Quick actions" className="mt-2 text-xs text-zinc-500">
            {ACTIONS.map((item) => (
              <Command.Item
                key={item.key}
                value={item.label}
                onSelect={() => go(item.path)}
                className="cursor-pointer rounded px-2 py-1.5 text-sm text-zinc-100 aria-selected:bg-zinc-800"
              >
                {item.label}
              </Command.Item>
            ))}
          </Command.Group>
        </Command.List>
      </Command>
    </div>
  );
}
