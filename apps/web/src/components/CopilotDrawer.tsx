export function CopilotDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null;
  return (
    <aside className="flex w-80 shrink-0 flex-col border-l border-zinc-800 bg-zinc-950">
      <div className="flex items-center justify-between border-b border-zinc-800 px-3 py-2">
        <p className="text-sm font-medium">Copilot</p>
        <button type="button" className="text-xs text-zinc-500" onClick={onClose}>
          Close
        </button>
      </div>
      <p className="p-3 text-sm text-zinc-500">Copilot arrives in a later workstream.</p>
    </aside>
  );
}
