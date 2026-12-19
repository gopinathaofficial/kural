import { Thumbnail } from "@remotion/player";
import { DEFAULT_BRAND } from "@kural/templates/brand";
import { Thumbnail as ThumbComp } from "@kural/templates/posts";
import { useEffect, useState } from "react";
import { Button } from "../../components/ui";

type Variant = { hook_text: string; layout: "face_left" | "big_text" | "split" };

export function ThumbnailLab({ assetId }: { assetId: string }) {
  const [variants, setVariants] = useState<Variant[]>([]);
  const [picked, setPicked] = useState<number | null>(null);

  useEffect(() => {
    fetch(`/api/assets/${encodeURIComponent(assetId)}`)
      .then((response) => response.json())
      .then((body: { doc?: { variants?: Variant[]; picked?: number } }) => {
        setVariants(body.doc?.variants ?? []);
        setPicked(typeof body.doc?.picked === "number" ? body.doc.picked : null);
      })
      .catch(() => setVariants([]));
  }, [assetId]);

  const pick = async (index: number) => {
    await fetch(`/api/posts/${encodeURIComponent(assetId)}/pick-thumbnail`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ index }),
    });
    setPicked(index);
  };

  return (
    <section className="space-y-6">
      <h1 className="text-xl font-semibold">Thumbnail lab</h1>
      <div>
        <h2 className="mb-2 text-sm text-zinc-400">YouTube home feed preview</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <FakeThumb label="Recent upload" />
          <FakeThumb label="Recent upload" />
          {variants.map((variant, index) => (
            <div key={variant.hook_text} className="space-y-2">
              <Thumbnail
                component={ThumbComp}
                compositionWidth={1280}
                compositionHeight={720}
                frameToDisplay={0}
                durationInFrames={1}
                fps={30}
                inputProps={{ variant, format: "youtube", brand: DEFAULT_BRAND }}
                style={{ width: "100%", aspectRatio: "16 / 9" }}
              />
              <Button variant={picked === index ? "primary" : "ghost"} onClick={() => void pick(index)}>
                Pick
              </Button>
            </div>
          ))}
        </div>
      </div>
      <div>
        <h2 className="mb-2 text-sm text-zinc-400">Instagram profile grid</h2>
        <div className="grid max-w-md grid-cols-3 gap-1">
          {variants.map((variant) => (
            <div key={`ig-${variant.hook_text}`} className="aspect-square overflow-hidden bg-zinc-900">
              <Thumbnail
                component={ThumbComp}
                compositionWidth={1280}
                compositionHeight={720}
                frameToDisplay={0}
                durationInFrames={1}
                fps={30}
                inputProps={{ variant, format: "youtube", brand: DEFAULT_BRAND }}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function FakeThumb({ label }: { label: string }) {
  return <div className="flex aspect-video items-end rounded bg-zinc-800 p-2 text-xs text-zinc-400">{label}</div>;
}
