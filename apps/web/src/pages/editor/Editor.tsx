import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, useLocation, useParams } from "react-router";
import { studio } from "../../api/studio";
import { AsyncPanel, NotFound, PageHeader } from "../../components/Studio";
import { assetPath, draftPath } from "../../nav";
import { AssetEditorFrame } from "./AssetEditorFrame";
import { FormatEditor } from "./FormatEditor";
import { reelDoc } from "./useReel";
import "./editor.css";

export function Editor() {
  const { assetId, projectId, scriptId } = useParams();
  const location = useLocation();
  const assets = useQuery({ ...studio.assets, enabled: !assetId && !scriptId });
  const asset = useQuery({ ...studio.asset(assetId ?? ""), enabled: !!assetId });
  const script = useQuery({ ...studio.script(scriptId ?? ""), enabled: !!scriptId });
  if (!assetId && !scriptId) {
    const reels = assets.data?.filter(item => item.kind === "reel");
    return <section className="work-page studio-stack">
      <PageHeader title="Choose a reel" />
      <AsyncPanel query={assets} name="reels">
        {reels?.map(row => <Link className="quiet" key={row.id} to={assetPath(row)}>
          {row.title} · v{row.current_version} · {row.id}
        </Link>)}
        {!reels?.length && assets.data && <Link className="quiet" to="/projects">No reels yet. View projects</Link>}
      </AsyncPanel>
      <Link className="quiet" to="/research">Find a standalone script in research history</Link>
    </section>;
  }
  if (scriptId) {
    if (!script.data) return <AsyncPanel page query={script} name="Script" />;
    const doc = reelDoc(script.data.reel_doc);
    if (!doc) return <NotFound title="This script has no usable scenes" to="/research" label="Research history" />;
    return <AssetEditorFrame key={`script:${scriptId}`} initial={{ id: scriptId, version: script.data.version, doc }} />;
  }
  const row = asset.data;
  if (!row) return <AsyncPanel page query={asset} name="Reel" />;
  if (projectId && projectId !== row.project_id) return <NotFound title="Draft not found in this project" />;
  if (!projectId && row.project_id) return <Navigate replace to={`${assetPath(row)}${location.search}`} />;
  if (row.kind !== "reel") return <FormatEditor key={`asset:${row.id}`} asset={row} />;
  const doc = reelDoc(row.doc);
  if (!doc) return <NotFound title="This draft has no usable scenes" to={draftPath(row.project_id)} label="Back to drafts" />;
  return <AssetEditorFrame key={`asset:${row.id}`} initial={{ id: row.id, version: row.current_version, doc, asset: row }} />;
}
