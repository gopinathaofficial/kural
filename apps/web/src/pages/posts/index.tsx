import { useParams } from "react-router";
import { PostsDesigner } from "./PostsDesigner";
import { ThumbnailLab } from "./ThumbnailLab";
import { useEffect, useState } from "react";
import { EmptyState, LoadingState } from "../../components/ui";
import { Link } from "../../components/Link";

export function Page() {
  const { assetId } = useParams();
  if (assetId) return <AssetPosts assetId={assetId} />;
  return <PostsIndex />;
}

function AssetPosts({ assetId }: { assetId: string }) {
  const [kind, setKind] = useState<string | null>(null);
  useEffect(() => {
    fetch(`/api/assets/${encodeURIComponent(assetId)}`)
      .then((response) => response.json())
      .then((body: { kind?: string }) => setKind(body.kind ?? "carousel"))
      .catch(() => setKind("carousel"));
  }, [assetId]);
  if (!kind) return <LoadingState />;
  if (kind === "thumbnail") return <ThumbnailLab assetId={assetId} />;
  return <PostsDesigner assetId={assetId} />;
}

function PostsIndex() {
  const [rows, setRows] = useState<Array<{ id: string; title: string; kind: string }> | null>(null);
  useEffect(() => {
    fetch("/api/posts")
      .then((response) => response.json())
      .then((body: Array<{ id: string; title: string; kind: string }>) => setRows(body))
      .catch(() => setRows([]));
  }, []);
  if (!rows) return <LoadingState />;
  if (!rows.length) return <EmptyState title="No posts yet" detail="Generate a pack, then open a carousel or thumbnail." />;
  return (
    <section className="space-y-3">
      <h1 className="text-xl font-semibold">Posts</h1>
      <ul className="space-y-2">
        {rows.map((row) => (
          <li key={row.id}>
            <Link to={`/posts/${row.id}`} className="text-sky-400">
              {row.title || row.kind}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
