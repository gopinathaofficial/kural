import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, useParams } from "react-router";
import { studio } from "../../api/studio";
import { AsyncPanel, PageHeader } from "../../components/Studio";
import { assetPath } from "../../nav";
import { FormatEditor } from "../editor/FormatEditor";
import "../editor/editor.css";

export function Page() {
  const { assetId } = useParams();
  if (assetId) return <AssetPosts assetId={assetId} />;
  return <PostsIndex />;
}

function AssetPosts({ assetId }: { assetId: string }) {
  const asset = useQuery(studio.asset(assetId));
  if (!asset.data) return <AsyncPanel page query={asset} name="Draft" />;
  if (asset.data.project_id) return <Navigate replace to={assetPath(asset.data)} />;
  return <FormatEditor asset={asset.data} />;
}

function PostsIndex() {
  const assets = useQuery(studio.assets);
  const rows = assets.data?.filter(row => row.kind !== "reel") ?? [];
  return <section className="work-page studio-stack">
    <PageHeader title="Posts" />
    <AsyncPanel query={assets} name="posts">
      {!rows.length && assets.data && <p className="notice">No visual or writing drafts yet. Create a project to start one.</p>}
      {rows.map(row => <Link key={row.id} className="quiet" to={assetPath(row)}>
        {row.title || row.kind} · v{row.current_version}
      </Link>)}
    </AsyncPanel>
  </section>;
}
