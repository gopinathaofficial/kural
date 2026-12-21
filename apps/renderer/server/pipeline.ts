import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { ensureBrowser, renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import { tts } from "../tools/tts.mjs";
import { verifyPrebuiltAudio } from "../tools/prebuilt-audio.mjs";
import { buildTimeline } from "../tools/build-timeline.mjs";
import { music } from "../tools/music.mjs";
import { sfx } from "../tools/sfx.mjs";
import { glMode } from "./gl";
import { bakeWorlds } from "./worlds";
import { jobDir, outputsFor, patchJob, type JobRecord } from "./jobs";
import type { ReelDoc } from "./schema";

type TimelineT = {
  fps: number;
  totalFrames: number;
  scenes: Array<{
    id: string;
    type: string;
    fromFrame: number;
    durationInFrames: number;
  }>;
};

export type PipelineConfig = {
  root: string;
  dataDir: string;
  origin: string;
  concurrency: number;
};

type Logger = {
  info: (msg: string) => void;
  error: (err: unknown) => void;
};

let bundleLocation: string | null = null;
let bundleError: string | null = null;
let bundling: Promise<string> | null = null;

const queue: Array<() => Promise<void>> = [];
let draining = false;

export function getBundleState(): { ready: boolean; error: string | null } {
  return { ready: Boolean(bundleLocation), error: bundleError };
}

export async function ensureBundle(root: string, log: Logger): Promise<string> {
  if (bundleLocation) return bundleLocation;
  if (bundling) return bundling;
  bundling = (async () => {
    log.info("Ensuring Remotion browser and bundling composition");
    await ensureBrowser();
    const location = await bundle({
      entryPoint: path.join(root, "src", "index.ts"),
      onProgress: () => undefined,
    });
    bundleLocation = location;
    bundleError = null;
    log.info(`Bundle ready at ${location}`);
    return location;
  })().catch((err) => {
    bundleError = err instanceof Error ? err.message : String(err);
    bundling = null;
    throw err;
  });
  return bundling;
}

export function enqueue<T>(task: () => Promise<T>): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    queue.push(async () => {
      try {
        resolve(await task());
      } catch (err) {
        reject(err);
      }
    });
    void drain();
  });
}

async function drain(): Promise<void> {
  if (draining) return;
  draining = true;
  while (queue.length) {
    const next = queue.shift();
    if (next) await next();
  }
  draining = false;
}

function hookText(doc: ReelDoc, timeline: TimelineT): string | null {
  const meta = (doc.meta ?? {}) as Record<string, unknown>;
  const title = timeline.scenes.find((s) => s.type === "title") as (TimelineT["scenes"][number] & { hook?: string }) | undefined;
  const candidates = [meta.hook, meta.thumbHook, title?.hook];
  for (const value of candidates) {
    if (typeof value === "string" && value.trim()) return value.trim();
  }
  return null;
}

function escapeDrawtext(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/:/g, "\\:").replace(/'/g, "\\'").replace(/%/g, "\\%");
}

function writeThumbnail(rawPath: string, outPath: string, hook: string | null): void {
  if (!hook) {
    fs.copyFileSync(rawPath, outPath);
    return;
  }
  const fontCandidates = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
  ];
  const font = fontCandidates.find((f) => fs.existsSync(f));
  const fontOpt = font ? `fontfile=${font}:` : "";
  const vf = `drawtext=${fontOpt}text='${escapeDrawtext(hook)}':fontsize=64:fontcolor=white:borderw=3:bordercolor=black:box=1:boxcolor=black@0.55:boxborderw=28:x=(w-text_w)/2:y=h*0.78`;
  execFileSync("ffmpeg", ["-y", "-i", rawPath, "-vf", vf, outPath], { stdio: "ignore" });
}

function titleFrame(timeline: TimelineT): number {
  const title = timeline.scenes.find((s) => s.type === "title") ?? timeline.scenes[0];
  if (!title) return 0;
  const settled = title.fromFrame + Math.min(Math.round(timeline.fps * 1.2), Math.max(0, title.durationInFrames - 1));
  return Math.min(settled, Math.max(0, timeline.totalFrames - 1));
}

async function compositionFor(serveUrl: string, timeline: TimelineT) {
  return selectComposition({
    serveUrl,
    id: "Reel",
    inputProps: { timeline },
    logLevel: "error",
  });
}

export async function runRenderJob(
  cfg: PipelineConfig,
  job: JobRecord,
  doc: ReelDoc,
  log: Logger,
): Promise<void> {
  const dir = jobDir(cfg.dataDir, job.jobId);
  fs.mkdirSync(path.join(dir, "audio"), { recursive: true });
  patchJob(cfg.dataDir, job.jobId, { status: "running", progress: 0.02, phase: "tts", error: null });

  try {
    const serveUrl = await ensureBundle(cfg.root, log);
    const audioMode = String((doc.meta as { audioMode?: string } | undefined)?.audioMode ?? "");
    let prebuiltTimings: unknown;
    if (audioMode === "prebuilt") {
      prebuiltTimings = verifyPrebuiltAudio(doc, dir);
    } else {
      await tts(doc, dir);
    }
    patchJob(cfg.dataDir, job.jobId, { progress: 0.22, phase: "timeline" });

    const sidecar = path.join(dir, "word-timings.json");
    const wordTimings = (doc as { wordTimings?: unknown }).wordTimings
      ?? prebuiltTimings
      ?? (fs.existsSync(sidecar) ? JSON.parse(fs.readFileSync(sidecar, "utf8")) : undefined);
    const timeline = buildTimeline(doc, dir, {
      audioBaseUrl: `${cfg.origin.replace(/\/$/, "")}/files/jobs/${job.jobId}`,
      assetBaseUrl: `${cfg.origin.replace(/\/$/, "")}/files/data`,
      wordTimings,
    }) as TimelineT;
    patchJob(cfg.dataDir, job.jobId, { progress: 0.28, phase: "music" });
    await music(timeline, dir);
    if ((timeline as { meta?: { sfx?: string } }).meta?.sfx) await sfx(timeline, dir);
    fs.writeFileSync(path.join(dir, "timeline.json"), JSON.stringify(timeline, null, 2));

    patchJob(cfg.dataDir, job.jobId, { progress: 0.34, phase: "render" });
    const baked = await bakeWorlds({
      timeline: timeline as never,
      serveUrl,
      dataDir: cfg.dataDir,
      origin: cfg.origin,
      concurrency: cfg.concurrency,
      log: (msg) => log.info(msg),
      onProgress: (p) => patchJob(cfg.dataDir, job.jobId, { progress: 0.34 + p * 0.1, phase: "worlds" }),
    });
    if (baked.skipped.length) log.info(`worlds over budget, rendering live: ${baked.skipped.join(", ")}`);
    fs.writeFileSync(path.join(dir, "timeline.json"), JSON.stringify(timeline, null, 2));
    const composition = await compositionFor(serveUrl, timeline);
    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      crf: 18,
      outputLocation: path.join(dir, "reel.mp4"),
      inputProps: { timeline },
      concurrency: cfg.concurrency,
      chromiumOptions: { gl: glMode() },
      logLevel: "error",
      onProgress: ({ progress }) => {
        patchJob(cfg.dataDir, job.jobId, {
          progress: Math.min(0.94, 0.44 + progress * 0.5),
          phase: "render",
        });
      },
    });

    patchJob(cfg.dataDir, job.jobId, { progress: 0.96, phase: "thumb" });
    const frame = titleFrame(timeline);
    const rawThumb = path.join(dir, "thumb.raw.png");
    await renderStill({
      composition,
      serveUrl,
      output: rawThumb,
      frame,
      inputProps: { timeline },
      imageFormat: "png",
      chromiumOptions: { gl: glMode() },
      logLevel: "error",
    });
    writeThumbnail(rawThumb, path.join(dir, "thumb.png"), hookText(doc, timeline));

    const { outputs, urls } = outputsFor(cfg.dataDir, job.jobId);
    patchJob(cfg.dataDir, job.jobId, {
      status: "done",
      progress: 1,
      phase: "done",
      error: null,
      outputs,
      urls,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    log.error(err);
    patchJob(cfg.dataDir, job.jobId, { status: "error", phase: "error", error: message });
  }
}

export async function renderJobStill(
  cfg: PipelineConfig,
  jobId: string,
  frame: number,
  log: Logger,
): Promise<{ path: string; url: string; frame: number }> {
  const dir = jobDir(cfg.dataDir, jobId);
  const timelinePath = path.join(dir, "timeline.json");
  if (!fs.existsSync(timelinePath)) {
    throw Object.assign(new Error(`timeline.json missing for job ${jobId}; render the job first`), { statusCode: 404 });
  }
  const timeline = JSON.parse(fs.readFileSync(timelinePath, "utf8")) as TimelineT;
  const max = Math.max(0, timeline.totalFrames - 1);
  if (!Number.isInteger(frame) || frame < 0 || frame > max) {
    throw Object.assign(new Error(`frame must be an integer in 0..${max}`), { statusCode: 400 });
  }
  const serveUrl = await ensureBundle(cfg.root, log);
  const composition = await compositionFor(serveUrl, timeline);
  const stillDir = path.join(dir, "stills");
  fs.mkdirSync(stillDir, { recursive: true });
  const output = path.join(stillDir, `f-${String(frame).padStart(4, "0")}.png`);
  await renderStill({
    composition,
    serveUrl,
    output,
    frame,
    inputProps: { timeline },
    imageFormat: "png",
    chromiumOptions: { gl: glMode() },
    logLevel: "error",
  });
  return {
    path: output,
    url: `/files/jobs/${jobId}/stills/f-${String(frame).padStart(4, "0")}.png`,
    frame,
  };
}
