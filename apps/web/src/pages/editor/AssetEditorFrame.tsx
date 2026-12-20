import { arrayMove } from "@dnd-kit/sortable";
import { PATTERNS, Reel, buildPreviewTimeline, type TimelineT } from "@kural/templates";
import { Player, type PlayerRef } from "@remotion/player";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useOutletContext, useSearchParams } from "react-router";
import { isRecord } from "../../api/normalize";
import { studio } from "../../api/studio";
import { Icon } from "../../components/Icon";
import { Overlay } from "../../components/Studio";
import { useMedia } from "../../lib/router";
import { EditControls, EditorDialogs, RevisionBar } from "./RevisionBar";
import { Inspector, SceneTools } from "./SceneTools";
import { useReel, type SavedReel } from "./useReel";

function clock(frames: number) {
  const seconds = Math.floor(frames / 30);
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

export function AssetEditorFrame({ initial }: { initial: SavedReel }) {
  const { header } = useOutletContext<{ header: HTMLDivElement | null }>();
  const [params, setParams] = useSearchParams();
  const reel = useReel(initial);
  const { doc } = reel;
  const brandKit = useQuery(studio.brand);
  const mobile = useMedia("(max-width: 767px)");
  const compact = useMedia("(max-width: 1199px)");
  const short = useMedia("(max-height: 640px)");
  const [inspector, setInspector] = useState(false);
  const [tool, setTool] = useState("Scenes");
  const [height, setHeight] = useState(200);
  const [collapse, setCollapse] = useState<boolean | null>(null);
  const collapsed = collapse ?? short;
  const [safe, setSafe] = useState(false);
  const [playing, setPlaying] = useState(false);
  const player = useRef<PlayerRef>(null);
  const last = `kural:scene:${initial.asset ? "asset" : "script"}:${initial.id}`;
  const [resume] = useState(() => sessionStorage.getItem(last));
  const selected = params.get("scene") ?? resume;
  const index = Math.max(0, doc.scenes.findIndex(scene => scene.id === selected));
  const scene = doc.scenes[index];
  const timeline = useMemo(() => {
    const { meta } = doc;
    const saved = isRecord(brandKit.data) ? brandKit.data : null;
    const embedded = isRecord(meta.brand) ? meta.brand : null;
    const brand = saved ?? embedded;
    const savedHandle = typeof saved?.handle === "string" ? saved.handle : "";
    const embeddedHandle = typeof embedded?.handle === "string" ? embedded.handle : "";
    const metaHandle = typeof meta.handle === "string" ? meta.handle : "";
    const handle = metaHandle.trim() || embeddedHandle.trim() || savedHandle;
    const mark = (typeof brand?.mark === "string" && brand.mark)
      || (typeof brand?.name === "string" && brand.name)
      || (typeof meta.brand === "string" && meta.brand.trim() && meta.brand !== "Studio" && meta.brand !== "Kural" ? meta.brand : "")
      || "Gopinath";
    const preview = buildPreviewTimeline({ ...doc, meta: {
      ...meta, brand: mark, handle,
      category: meta.category ?? "", title: meta.title ?? "",
    } });
    if (brand) Object.assign(preview.meta, { brand: { ...brand, handle, mark: typeof brand.mark === "string" ? brand.mark : mark } });
    else Object.assign(preview.meta, { brand: { name: mark, mark: "G/", handle }, handle });
    return preview;
  }, [doc, brandKit.data]);
  const start = timeline.scenes[index].fromFrame;
  const [frame, setFrame] = useState(start);
  const [initialFrame] = useState(start);
  const requestedSeek = useRef<string | null>(null);
  const select = (id: string) => {
    player.current?.pause();
    sessionStorage.setItem(last, id);
    const next = new URLSearchParams(params);
    next.set("scene", id);
    setParams(next, { replace: true, preventScrollReset: true });
    const at = timeline.scenes.find(item => item.id === id);
    if (at) player.current?.seekTo(at.fromFrame);
    requestedSeek.current = id;
  };
  const reorder = (from: number, to: number) => {
    if (from === to || from < 0 || to < 0) return;
    reel.edit({ ...doc, scenes: arrayMove(doc.scenes, from, to) });
    select(doc.scenes[from].id);
  };
  useEffect(() => {
    if (requestedSeek.current === scene.id) {
      player.current?.seekTo(start);
      requestedSeek.current = null;
    }
  }, [scene.id, start, timeline]);
  useEffect(() => {
    const node = player.current;
    if (!node) return;
    const onFrame = () => setFrame(node.getCurrentFrame());
    const play = () => setPlaying(true);
    const pause = () => setPlaying(false);
    node.addEventListener("frameupdate", onFrame);
    node.addEventListener("play", play);
    node.addEventListener("pause", pause);
    node.addEventListener("ended", pause);
    return () => {
      node.removeEventListener("frameupdate", onFrame);
      node.removeEventListener("play", play);
      node.removeEventListener("pause", pause);
      node.removeEventListener("ended", pause);
    };
  }, []);
  function toggle() {
    const node = player.current;
    if (node?.isPlaying()) node.pause();
    else node?.play();
  }
  function seek(value: number) {
    player.current?.seekTo(Math.max(0, Math.min(value, timeline.totalFrames - 1)));
  }
  useEffect(() => {
    const shortcut = (e: KeyboardEvent) => {
      if (e.defaultPrevented || document.querySelector("dialog[open]:not(.inspector-sheet)")) return;
      const key = e.key.toLowerCase();
      const modified = e.ctrlKey || e.metaKey;
      if (modified && key === "s") {
        e.preventDefault();
        if (!e.repeat) void reel.save();
        return;
      }
      if ((e.target as HTMLElement)?.closest("input,textarea,select,[contenteditable=true]")) return;
      if (modified && (key === "z" || key === "y")) {
        e.preventDefault();
        reel.move(key === "z" && !e.shiftKey);
      }
      if (modified || e.altKey) return;
      if (e.code === "Space" && !(e.target as HTMLElement)?.closest("button,a,summary")) {
        e.preventDefault();
        if (!e.repeat) toggle();
      }
      if (key === "k") player.current?.pause();
      if (key === "j" || key === "l") seek((player.current?.getCurrentFrame() ?? 0) + (key === "j" ? -30 : 30));
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  });
  const scenes = <SceneTools reel={reel} index={index} timeline={timeline} select={select} reorder={reorder} />;
  const editor = <Inspector key={tool} reel={reel} index={index} audio={tool === "Audio"} />;
  const lanes = <Timeline timeline={timeline} index={index} frame={frame} select={select} />;
  const title = typeof scene.headline === "string" ? scene.headline : scene.type;
  const playback = <div className="playback">
    <button className="icon-control" aria-label={playing ? "Pause" : "Play"} onClick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
    <code>{clock(frame)} / {clock(timeline.totalFrames)}</code>
    <input aria-label="Scrub preview" type="range" min={0} max={timeline.totalFrames - 1} value={frame}
      onChange={event => seek(Number(event.target.value))} />
    <button className="tool-tab safe-toggle" aria-pressed={safe} onClick={() => setSafe(!safe)}>Safe areas</button>
    {!mobile && <button className="icon-control" title={collapsed ? "Expand timeline" : "Collapse timeline"}
      aria-label={collapsed ? "Expand timeline" : "Collapse timeline"} onClick={() => setCollapse(!collapsed)}>
      <Icon name={collapsed ? "up" : "down"} /></button>}
  </div>;
  return <div className="editor-wrap" data-scene={scene.id}>
    {header && createPortal(<RevisionBar reel={reel} />, header)}
    {reel.error && <div className="notice" role="alert">{reel.error}
      <button className="quiet" onClick={() => void reel.save()}>Retry</button>
    </div>}
    <div className="asset-frame" style={{ "--lane-height": `${collapsed ? 56 : height}px` } as CSSProperties}>
      {!mobile && scenes}
      <section aria-label="Reel preview" className="stage">
        <div className="stage-heading">
          <span>Preview 9:16</span>
          {compact && !mobile && <button className="control" onClick={() => setInspector(true)}>Edit scene</button>}
        </div>
        <div className="stage-fit">
          <div className="composition" data-safe={safe}>
            <div className="composition-copy">
              <p>{typeof scene.headline === "string" && scene.headline ? scene.headline : scene.type}</p>
              {scene.narration ? <p>{scene.narration}</p> : <p>No narration is saved for this scene.</p>}
            </div>
            <Player ref={player} component={Reel} inputProps={{ timeline }} initialFrame={initialFrame}
              durationInFrames={timeline.totalFrames} compositionWidth={1080} compositionHeight={1920}
              fps={timeline.fps} spaceKeyToPlayOrPause={false} style={{ width: "100%", height: "100%" }}
              errorFallback={({ error }: { error: Error }) => <p className="failure">{error.message}</p>} />
          </div>
        </div>
        <p className="scene-caption">{Object.hasOwn(PATTERNS, scene.type) ? title : `Preview unavailable for ${scene.type}`}</p>
      </section>
      {!compact && editor}
      {compact && !mobile && inspector && !reel.conflict && reel.blocker.state !== "blocked" &&
        <Overlay className="inspector-sheet" title="Edit scene" onClose={() => setInspector(false)}>
          <EditControls reel={reel} />{editor}
        </Overlay>}
      {mobile ? <>
        {playback}
        <div className="mobile-tools">
          <EditControls reel={reel} />
          {tool === "Scenes" ? scenes : tool === "Timeline" ? lanes : editor}
        </div>
        <div className="tool-switch">
          {["Scenes", "Edit", "Audio", "Timeline"].map(name => <button key={name} className="tool-tab"
            aria-pressed={tool === name} onClick={() => setTool(name)}>{name}</button>)}
        </div>
      </> : <section className="timeline" aria-label="Timeline">
        {!collapsed && <input className="resize-lanes" type="range" min={160} max={340} step={8} value={height}
          aria-label="Timeline height" onChange={e => setHeight(Number(e.target.value))}
          onPointerDown={e => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); }}
          onPointerMove={e => {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) setHeight(Math.min(340, Math.max(160, window.innerHeight - e.clientY)));
          }} />}
        {playback}{!collapsed && lanes}
      </section>}
    </div>
    <EditorDialogs reel={reel} />
  </div>;
}

function Timeline({ timeline, index, frame, select }: {
  timeline: TimelineT; index: number; frame: number; select: (id: string) => void;
}) {
  const [scale, setScale] = useState(1);
  return <div className="tracks">
    <div className="track-labels">
      <div className="action-row">
        <button className="icon-control" disabled={scale <= 1} onClick={() => setScale(scale - 1)}><span aria-hidden="true">−</span><span className="sr-only">Zoom out</span></button>
        <button className="icon-control" disabled={scale >= 5} onClick={() => setScale(scale + 1)}><span aria-hidden="true">+</span><span className="sr-only">Zoom in</span></button>
      </div>
      <span>Scenes</span><span>Narration</span>
    </div>
    <div className="track-scroll">
      <div className="track-content" style={{ width: `${scale * 100}%`, minWidth: timeline.scenes.length * 112 }}>
        <div className="ruler"><code>00:00</code><code>{clock(timeline.totalFrames)}</code></div>
        {timeline.scenes.map((item, i) => <div key={item.id} className="track-segment"
          style={{ left: `${item.fromFrame * 100 / timeline.totalFrames}%`, width: `${item.durationInFrames * 100 / timeline.totalFrames}%` }}>
          <button aria-description={`Seek to scene ${i + 1}`} aria-pressed={index === i} onClick={() => select(item.id)}>{item.id}</button>
          <p>{item.narration || "Silent"}</p>
        </div>)}
        <div className="playhead" style={{ left: `${frame * 100 / timeline.totalFrames}%` }} />
      </div>
    </div>
  </div>;
}
