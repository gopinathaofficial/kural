import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { getClient } from "../../api/client";
import { studio } from "../../api/studio";
import { Icon } from "../../components/Icon";
import { Overlay } from "../../components/Studio";
import { useMedia } from "../../lib/router";
import { revision } from "../../lib/work";
import { draftPath } from "../../nav";
import { reelIssues } from "./sceneShape";
import type { useReel } from "./useReel";

type Props = { reel: ReturnType<typeof useReel> };

export function RevisionBar({ reel }: Props) {
  const { saved, dirty, saving, save } = reel;
  const { asset, version } = saved;
  const name = asset?.title || String(saved.doc.meta.title || saved.id);
  const compact = useMedia("(max-width: 767px)");
  const backLabel = asset ? "Drafts" : "Research";
  return <div className="revision-bar">
    <Link className="back-to-drafts" to={asset ? `${draftPath(asset.project_id)}#asset-${asset.id}` : "/research"}
      aria-label={compact ? (asset ? "Drafts" : "Research history") : undefined}><Icon name="back" /><span>{backLabel} /</span></Link>
    <h1 title={name}>{name} / Reel</h1>
    <EditControls reel={reel} />
    <button className="control primary" disabled={saving} onClick={() => void save(true)}>{dirty ? "Save and review" : `Review v${version}`}</button>
  </div>;
}

export function EditControls({ reel }: Props) {
  const { saved, dirty, saving, error, move, save } = reel;
  const status = saving ? "Saving…" : error ? "Save failed" : dirty ? "Unsaved changes" : `Saved v${saved.version}`;
  return <div className="action-row edit-controls">
    <span className={error ? "failure" : "meta"} role="status">{status}</span>
    <button className="icon-control" title="Undo" aria-label="Undo" disabled={!reel.canUndo || saving} onClick={() => move(true)}><Icon name="undo" /></button>
    <button className="icon-control" title="Redo" aria-label="Redo" disabled={!reel.canRedo || saving} onClick={() => move(false)}><Icon name="redo" /></button>
    <button className="quiet" disabled={!dirty || saving} onClick={() => void save()}>Save</button>
  </div>;
}

export function EditorDialogs({ reel }: Props) {
  const { blocker, conflict, reviewing, doc, saved, discard, keep } = reel;
  const [compare, setCompare] = useState(false);
  if (blocker.state === "blocked") return <Overlay kind="dialog" title="Leave editor?" onClose={blocker.reset}>
    <p>{reel.saving ? "A revision is being saved. Wait for it to finish." : "Leaving will discard unsaved changes."}</p>
    <div className="action-row">
      <button className="control" onClick={blocker.reset}>Keep working</button>
      <button className="control primary" disabled={reel.saving} onClick={blocker.proceed}>Leave editor</button>
    </div>
  </Overlay>;
  if (conflict) return <Overlay kind="dialog" title="Revision conflict" onClose={keep}>
    <p>Editing v{saved.version} · Server v{conflict.version}. Your working copy is intact.</p>
    {compare && <div className="compare">
      <h3>Working copy</h3><pre>{JSON.stringify(doc, null, 2)}</pre>
      <h3>Server version</h3><pre>{JSON.stringify(conflict.doc, null, 2)}</pre>
    </div>}
    <div className="action-row">
      <button className="control" onClick={() => setCompare(!compare)}>Compare</button>
      <button className="control" onClick={() => {
        if (window.confirm("Discard local edits and reload the server version?")) discard(conflict);
      }}>Reload</button>
      <button className="control primary" onClick={keep}>Keep working copy</button>
    </div>
  </Overlay>;
  return reviewing ? <ReviewDialog reel={reel} /> : null;
}

function ReviewDialog({ reel }: Props) {
  const client = useQueryClient();
  const { saved, current, setReviewing } = reel;
  const { asset, doc, version } = saved;
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState("");
  const [error, setError] = useState("");
  const issues = [
    ...(asset ? revision(asset)?.validation?.violations ?? [] : []),
    ...reelIssues(doc).map(message => ({ message })),
  ];
  async function confirm() {
    setBusy(true);
    setError("");
    try {
      const fresh = await current();
      if (fresh.version !== version) throw new Error("The saved version changed. Close and compare before reviewing again.");
      const problems = reelIssues(fresh.doc);
      if (problems.length) throw new Error(problems[0]);
      if (asset) {
        const response = await studio.assetAction(asset.id, "approve", { expected_version: version });
        if (response.current_version !== version) throw new Error("This approval could not be verified. Reload the draft.");
        const rendered = await studio.assetAction(asset.id, "render", { expected_version: version });
        setResult(rendered.job_id
          ? `Approved and queued render ${rendered.job_id} for v${version}. Nothing was posted.`
          : `Approved v${version}. Render did not return a job. Nothing was posted.`);
        for (const key of ["asset", "assets", "project", "jobs"]) void client.invalidateQueries({ queryKey: [key] });
      } else {
        await getClient().renderScript(saved.id);
        setResult(`Render requested for v${version}.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed.");
    } finally {
      setBusy(false);
    }
  }
  return <Overlay kind="dialog" className="review-dialog" title={`Review reel · v${version}`} onClose={() => !busy && setReviewing(false)}>
    <p>{String(doc.meta.title ?? asset?.title ?? "")} · {doc.scenes.length} scenes</p>
    {doc.scenes.map((scene, i) => <section key={scene.id}>
      <h3>Scene {i + 1} · {scene.type}</h3><p className="reading">{scene.narration || scene.id}</p>
    </section>)}
    {issues.map((issue, i) => <p key={i} className="warning">{issue.message || JSON.stringify(issue)}</p>)}
    <p className="meta">{asset
      ? `Approve and render this saved revision. The renderer binds export to v${version}.`
      : "Approve this exact script in its original run before rendering."} Nothing will be posted.</p>
    {error && <p role="alert" className="failure">{error}</p>}
    <div className="review-footer">
      {result ? <p role="status">{result}</p> : issues.length ?
        <button className="control primary" onClick={() => setReviewing(false)}>Fix issues</button> :
        <button className="control primary" disabled={busy} onClick={() => void confirm()}>
          {asset ? "Approve and render" : "Render approved script"} v{version}
        </button>}
    </div>
  </Overlay>;
}
