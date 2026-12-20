import { useState } from "react";
import type { Asset } from "../api/studio";
import { excerpt, revision } from "../lib/work";

const IMAGE = /\.(png|jpe?g|webp|gif)$/i;

function fileUrl(item?: { url?: string | null; path?: string | null } | null) {
  if (!item) return null;
  if (item.url?.startsWith("/api/")) return item.url;
  const path = item.path ?? item.url ?? "";
  if (!path || !IMAGE.test(path)) return null;
  if (path.startsWith("/api/")) return path;
  return `/api/files/${path.replace(/^\/+/, "")}`;
}

function coverUrl(asset?: Asset) {
  if (!asset) return null;
  if (asset.thumb_url?.startsWith("/api/")) return asset.thumb_url;
  const current = revision(asset);
  const files = [...(asset.files ?? []), ...(current?.files ?? [])];
  const preferred = files.find(item => item.role === "thumb" || item.kind === "thumb" || item.role === "cover");
  return fileUrl(preferred) ?? files.map(fileUrl).find(Boolean) ?? null;
}

export function Cover({ asset, large = false }: { asset?: Asset; large?: boolean }) {
  const url = coverUrl(asset);
  const [failed, setFailed] = useState(false);
  const showImage = !!url && !failed;
  const text = asset ? excerpt(asset) : "";
  return <div className={large ? "work-cover large" : "work-cover"} aria-hidden={showImage ? true : undefined}>
    {showImage ? <img src={url} alt="" onError={() => setFailed(true)} />
      : text ? <span>{text}</span>
      : <span className="meta">{large ? "No cover" : "Draft"}</span>}
  </div>;
}
