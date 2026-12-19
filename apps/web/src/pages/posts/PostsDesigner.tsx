import { DndContext, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { SortableContext, arrayMove, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Thumbnail } from "@remotion/player";
import { DEFAULT_BRAND } from "@kural/templates/brand";
import { Slide } from "@kural/templates/posts";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Button, Field, Input, Select, Textarea } from "../../components/ui";

type SlideDoc = {
  kind: string;
  title: string;
  body?: string | null;
  bullets?: string[];
  code?: { lang?: string; lines?: string[]; highlight?: number[] } | null;
  diagram?: { mermaid?: string | null } | null;
  image_prompt?: string | null;
  image_path?: string | null;
  alt?: string;
};

type AssetDetail = {
  id: string;
  kind: string;
  doc: { slides?: SlideDoc[]; caption?: string; hashtags?: string[]; title?: string };
  files?: Array<{ url?: string; kind?: string; path?: string }>;
};

const KINDS = ["cover", "concept", "code", "diagram", "list", "compare", "stat", "quote", "recap", "cta"];

export function PostsDesigner({ assetId }: { assetId: string }) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<AssetDetail | null>(null);
  const [selected, setSelected] = useState(0);
  const [format, setFormat] = useState<"carousel" | "linkedin_doc" | "x">("carousel");
  const [captionTab, setCaptionTab] = useState<"ig" | "li" | "x">("ig");
  const sensors = useSensors(useSensor(PointerSensor));

  const assetQuery = useQuery({
    queryKey: ["asset", assetId],
    queryFn: async () => {
      const response = await fetch(`/api/assets/${encodeURIComponent(assetId)}`);
      return (await response.json()) as AssetDetail;
    },
  });
  const asset = draft ?? assetQuery.data ?? null;

  const load = async () => {
    setDraft(null);
    await queryClient.invalidateQueries({ queryKey: ["asset", assetId] });
  };

  const slides = asset?.doc.slides ?? [];
  const slide = slides[selected];

  const save = async (nextSlides: SlideDoc[], caption?: string) => {
    if (!asset) return;
    const doc = { ...asset.doc, slides: nextSlides, caption: caption ?? asset.doc.caption ?? "" };
    await fetch(`/api/assets/${encodeURIComponent(assetId)}/versions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc: asset.kind === "carousel" ? { ...doc, hashtags: asset.doc.hashtags ?? [] } : doc }),
    });
    await load();
  };

  const onDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = slides.findIndex((_, index) => String(index) === String(active.id));
    const newIndex = slides.findIndex((_, index) => String(index) === String(over.id));
    void save(arrayMove(slides, oldIndex, newIndex));
  };

  const preview = useMemo(() => slide ?? { kind: "concept", title: "Slide" }, [slide]);

  if (!asset) return <p className="text-sm text-zinc-500">Loading designer…</p>;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-xl font-semibold">Post designer</h1>
        {(["carousel", "linkedin_doc", "x"] as const).map((item) => (
          <Button key={item} variant={format === item ? "primary" : "ghost"} onClick={() => setFormat(item)}>
            {item === "carousel" ? "IG carousel" : item === "linkedin_doc" ? "LinkedIn document" : "X images"}
          </Button>
        ))}
        <Button
          onClick={() => {
            void fetch(`/api/assets/${encodeURIComponent(assetId)}/render`, { method: "POST" }).then(() => load());
          }}
        >
          Render all
        </Button>
        {(asset.files ?? [])
          .filter((file) => file.kind === "pdf" || file.kind === "zip")
          .map((file) => (
            <a key={file.path} href={file.url} className="text-sm text-sky-400">
              Download {file.kind}
            </a>
          ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[220px_1fr_280px]">
        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
          <SortableContext items={slides.map((_, index) => String(index))} strategy={verticalListSortingStrategy}>
            <ol className="space-y-2">
              {slides.map((item, index) => (
                <SortableSlide key={`${item.title}-${index}`} id={String(index)} active={index === selected} title={item.title} onSelect={() => setSelected(index)} />
              ))}
            </ol>
          </SortableContext>
        </DndContext>
        <div className="flex justify-center rounded-lg border border-zinc-800 bg-zinc-900 p-4">
          <Thumbnail
            component={Slide}
            compositionWidth={1080}
            compositionHeight={1350}
            frameToDisplay={0}
            durationInFrames={1}
            fps={30}
            inputProps={{ slide: preview, index: selected, total: slides.length, brand: DEFAULT_BRAND }}
            style={{ width: 270, height: 338 }}
          />
        </div>
        <div className="space-y-3">
          {slide ? (
            <>
              <Field label="Kind" htmlFor="kind">
                <Select
                  id="kind"
                  value={slide.kind}
                  onChange={(event) => {
                    const next = slides.map((item, index) => (index === selected ? { ...item, kind: event.target.value } : item));
                    void save(next);
                  }}
                >
                  {KINDS.map((kind) => (
                    <option key={kind}>{kind}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Title" htmlFor="slide-title">
                <Input
                  id="slide-title"
                  value={slide.title}
                  onChange={(event) => {
                    const next = slides.map((item, index) => (index === selected ? { ...item, title: event.target.value } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
              </Field>
              <Field label="Body" htmlFor="slide-body">
                <Textarea
                  id="slide-body"
                  value={slide.body ?? ""}
                  onChange={(event) => {
                    const next = slides.map((item, index) => (index === selected ? { ...item, body: event.target.value } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
              </Field>
              <Field label="Bullets" htmlFor="bullets">
                <Textarea
                  id="bullets"
                  value={(slide.bullets ?? []).join("\n")}
                  onChange={(event) => {
                    const bullets = event.target.value.split("\n").filter(Boolean).slice(0, 5);
                    const next = slides.map((item, index) => (index === selected ? { ...item, bullets } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
              </Field>
              <Field label="Code" htmlFor="code">
                <Select
                  id="lang"
                  value={slide.code?.lang ?? "python"}
                  onChange={(event) => {
                    const next = slides.map((item, index) =>
                      index === selected ? { ...item, code: { ...(item.code ?? {}), lang: event.target.value } } : item,
                    );
                    void save(next);
                  }}
                >
                  <option>python</option>
                  <option>ts</option>
                  <option>go</option>
                </Select>
                <Textarea
                  id="code"
                  value={(slide.code?.lines ?? []).join("\n")}
                  onChange={(event) => {
                    const lines = event.target.value.split("\n");
                    const next = slides.map((item, index) => (index === selected ? { ...item, code: { ...(item.code ?? {}), lines } } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
              </Field>
              <Field label="Mermaid" htmlFor="mermaid">
                <Textarea
                  id="mermaid"
                  value={slide.diagram?.mermaid ?? ""}
                  onChange={(event) => {
                    const next = slides.map((item, index) =>
                      index === selected ? { ...item, diagram: { mermaid: event.target.value } } : item,
                    );
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
                <pre className="mt-2 whitespace-pre-wrap rounded bg-zinc-900 p-2 text-xs text-zinc-400">{slide.diagram?.mermaid}</pre>
              </Field>
              <Field label="Image prompt" htmlFor="prompt">
                <Input
                  id="prompt"
                  value={slide.image_prompt ?? ""}
                  onChange={(event) => {
                    const next = slides.map((item, index) => (index === selected ? { ...item, image_prompt: event.target.value } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                />
                <Button
                  className="mt-2"
                  variant="ghost"
                  onClick={() => {
                    void fetch(`/api/assets/${encodeURIComponent(assetId)}/illustrate`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ prompt: slide.image_prompt || slide.title, slide_index: selected }),
                    }).then(() => load());
                  }}
                >
                  Generate
                </Button>
              </Field>
              <Field label="Alt text" htmlFor="alt">
                <Textarea
                  id="alt"
                  value={slide.alt ?? ""}
                  onChange={(event) => {
                    const next = slides.map((item, index) => (index === selected ? { ...item, alt: event.target.value } : item));
                    setDraft({ ...asset, doc: { ...asset.doc, slides: next } });
                  }}
                  onBlur={() => void save(slides)}
                />
              </Field>
            </>
          ) : null}
        </div>
      </div>
      <div className="flex gap-2">
        <Button
          variant="ghost"
          onClick={() => void save([...slides, { kind: "concept", title: "New slide", alt: "New slide" }])}
        >
          Add
        </Button>
        <Button
          variant="ghost"
          onClick={() => slide && void save([...slides, { ...slide, title: `${slide.title} copy` }])}
        >
          Duplicate
        </Button>
        <Button
          variant="danger"
          onClick={() => void save(slides.filter((_, index) => index !== selected))}
        >
          Delete
        </Button>
      </div>
      <div>
        <div className="mb-2 flex gap-2">
          {(["ig", "li", "x"] as const).map((tab) => (
            <Button key={tab} variant={captionTab === tab ? "primary" : "ghost"} onClick={() => setCaptionTab(tab)}>
              {tab.toUpperCase()} caption
            </Button>
          ))}
        </div>
        <Textarea
          value={asset.doc.caption ?? ""}
          onChange={(event) => setDraft({ ...asset, doc: { ...asset.doc, caption: event.target.value } })}
          onBlur={() => void save(slides, asset.doc.caption)}
        />
      </div>
    </section>
  );
}

function SortableSlide({ id, title, active, onSelect }: { id: string; title: string; active: boolean; onSelect: () => void }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id });
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`cursor-pointer rounded border px-2 py-2 text-sm ${active ? "border-sky-400" : "border-zinc-800"}`}
      onClick={onSelect}
      {...attributes}
      {...listeners}
    >
      {title}
    </li>
  );
}
