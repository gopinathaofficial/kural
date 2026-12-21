import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "./api";
import type { Scene, useReel } from "./useReel";

type Visual = {
  backdrop?: { kind: string; query?: string; prompt?: string; treatment?: string; engine?: string };
  world?: { kit: string };
  camera?: { move: string }[];
  cues?: { do: string; value?: string }[];
  grade?: { look?: string };
  transitionOut?: { kind: string };
  locked?: boolean;
};
type Shot = { scene_id: string; type?: string; visual: Visual | null; cost: number; locked: boolean };
type Shots = { version: number; shots: Shot[]; gpu_minutes: number; budget: { max_gpu_minutes: number } };

const post = <T,>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

function describe(visual: Visual | null): string {
  if (!visual) return "No cinematic shot";
  const parts: string[] = [];
  const b = visual.backdrop;
  if (visual.world) parts.push(`3D ${visual.world.kit}`);
  if (b && b.kind !== "gradient" && b.kind !== "none") {
    parts.push(`${b.kind}${b.query ? ` · ${b.query}` : ""}${b.treatment ? ` · ${b.treatment}` : ""}${b.engine ? ` · ${b.engine}` : ""}`);
  }
  if (visual.camera?.length) parts.push(`camera ${visual.camera.map(c => c.move).join(", ")}`);
  const year = visual.cues?.find(c => c.do === "eraTicker");
  if (year) parts.push(`year ${year.value}`);
  if (visual.grade?.look && visual.grade.look !== "none") parts.push(`${visual.grade.look} grade`);
  if (visual.transitionOut && visual.transitionOut.kind !== "none") parts.push(`${visual.transitionOut.kind} out`);
  return parts.join(" · ") || "Plain gradient";
}

export function ShotList({ reel, scene }: { reel: ReturnType<typeof useReel>; scene: Scene }) {
  const client = useQueryClient();
  const script = !reel.saved.asset;
  const base = `/scripts/${encodeURIComponent(reel.saved.id)}`;
  const [data, setData] = useState<Shots | null>(null);
  const [notice, setNotice] = useState("");
  useEffect(() => {
    if (!script) return;
    let live = true;
    api<Shots>(`${base}/visuals`).then(value => { if (live) setData(value); }).catch(() => undefined);
    return () => { live = false; };
  }, [base, script, reel.saved.version]);
  const sync = async <T extends Shots>(result: T) => {
    setData(result);
    reel.discard(await reel.current());
    void client.invalidateQueries({ queryKey: ["run"] });
    void client.invalidateQueries({ queryKey: ["script", reel.saved.id] });
  };
  const run = useMutation({
    mutationFn: async (action: () => Promise<Shots>) => { setNotice(""); await sync(await action()); },
    onError: error => setNotice(error.message),
  });
  if (!script) return <p className="meta">Shot lists are available while editing a script.</p>;
  const blocked = reel.dirty || run.isPending;
  const version = data?.version ?? reel.saved.version;
  const over = !!data && data.gpu_minutes > data.budget.max_gpu_minutes;
  const toggleLock = (shot: Shot) => {
    const visual = shot.visual;
    if (!visual) return;
    run.mutate(() => api<Shots>(`${base}/scenes/${encodeURIComponent(shot.scene_id)}/visual`, {
      method: "PUT", body: JSON.stringify({ ...visual, locked: !shot.locked }),
    }));
  };
  return <div className="studio-stack">
    <p className="meta">The director proposes a shot per scene. Review, re-roll or lock them, then approve. Nothing is generated until you approve.</p>
    {reel.dirty && <p className="meta">Save your edits before using the director.</p>}
    <div className="action-row">
      <button className="control" disabled={blocked} onClick={() => run.mutate(async () => (await post<Shots>(`${base}/visuals/propose`)))}>
        {run.isPending ? "Working…" : data?.shots.some(s => s.visual) ? "Propose again" : "Propose shot list"}
      </button>
    </div>
    {data && <>
      <p className="meta">Estimated GPU time {data.gpu_minutes} of {data.budget.max_gpu_minutes} min{over && " · over budget"}</p>
      <ol className="shot-list">
        {data.shots.map(shot => <li key={shot.scene_id} className="shot" aria-current={shot.scene_id === scene.id}>
          <strong>{shot.scene_id}</strong>
          <span>{describe(shot.visual)}</span>
          <span className="meta">{shot.cost ? `~${shot.cost} min GPU` : "no GPU"}</span>
          <span className="action-row">
            <button className="quiet" disabled={blocked || !shot.visual || shot.locked}
              onClick={() => run.mutate(() => post<Shots>(`${base}/scenes/${encodeURIComponent(shot.scene_id)}/visual/reroll`, { variant: Math.floor(Math.random() * 6) + 1 }))}>
              Re-roll
            </button>
            <button className="quiet" disabled={blocked || !shot.visual} aria-pressed={shot.locked} onClick={() => toggleLock(shot)}>
              {shot.locked ? "Unlock" : "Lock"}
            </button>
            <button className="quiet" disabled={blocked || !shot.visual} onClick={() => run.mutate(() => api<Shots>(
              `${base}/scenes/${encodeURIComponent(shot.scene_id)}/visual`, { method: "PUT", body: "null" }))}>
              Clear
            </button>
          </span>
        </li>)}
      </ol>
      <div className="action-row">
        <button className="control" disabled={blocked || over || !data.shots.some(s => s.visual)}
          onClick={() => run.mutate(async () => {
            const result = await post<Shots & { render_id?: string }>(`${base}/visuals/approve`, { version, render: true });
            setNotice(result.render_id ? `Approved. Rendering ${result.render_id}.` : "Approved.");
            return result;
          })}>Approve and render</button>
        <button className="quiet" disabled={blocked || !data.shots.some(s => s.visual)}
          onClick={() => run.mutate(async () => {
            const result = await post<Shots>(`${base}/visuals/approve`, { version });
            setNotice("Approved. Render when ready.");
            return result;
          })}>Approve only</button>
      </div>
    </>}
    {notice && <p role="status" className="meta">{notice}</p>}
  </div>;
}
