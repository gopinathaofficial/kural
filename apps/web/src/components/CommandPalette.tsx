import { useQuery } from "@tanstack/react-query";
import { Command } from "cmdk";
import { useNavigate } from "react-router";
import { studio } from "../api/studio";
import { commands, paths, projectPath } from "../nav";

export function CommandPalette({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const projects = useQuery(studio.projects);
  const ideas = useQuery(studio.ideas);
  const go = (path: string) => { onClose(); void navigate(path); };
  return <Command label="Search studio">
    <Command.Input data-initial-focus="" placeholder="Search projects, ideas and actions…" />
    <Command.List>
      <Command.Empty>No matches.</Command.Empty>
      <Command.Group heading="Pages and actions">
        {commands.map(([key, label]) => <Command.Item key={key} value={`${label} ${paths[key]}`}
          onSelect={() => go(paths[key])}>{label}</Command.Item>)}
      </Command.Group>
      <Command.Group heading="Projects">
        {projects.data?.map(row => <Command.Item key={row.id} value={`project ${row.title} ${row.id}`}
          onSelect={() => go(projectPath(row.id))}>{row.title} <code>{row.id.slice(-6)}</code></Command.Item>)}
      </Command.Group>
      <Command.Group heading="Ideas">
        {ideas.data?.map(row => <Command.Item key={row.id} value={`idea ${row.title} ${row.id}`}
          onSelect={() => go(`/ideas?idea=${encodeURIComponent(row.id)}`)}>{row.title}</Command.Item>)}
      </Command.Group>
    </Command.List>
    {(projects.error || ideas.error) && <p role="alert">Some results are unavailable.
      <button className="quiet" onClick={() => { void projects.refetch(); void ideas.refetch(); }}>Retry</button>
    </p>}
  </Command>;
}
