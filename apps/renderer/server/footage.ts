import fs from "node:fs";
import path from "node:path";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import { ensureBundle, type PipelineConfig } from "./pipeline";
import { glMode } from "./gl";
import { jobDir, patchJob, putJob, type JobRecord } from "./jobs";

type Logger = { info: (msg: string) => void; error: (err: unknown) => void };

export type FootageBody = {
  jobId: string;
  editId?: string;
  version?: number;
  edl: Record<string, unknown>;
  srcPath: string;
  crop?: unknown;
  words?: unknown;
  brand?: Record<string, unknown>;
  outDir?: string;
};

function fileUrl(origin: string, absPath: string, dataDir: string): string {
  const rel = path.relative(dataDir, absPath).split(path.sep).join("/");
  return `${origin.replace(/\/$/, "")}/files/data/${rel}`;
}

export async function runFootageJob(
  cfg: PipelineConfig,
  job: JobRecord,
  body: FootageBody,
  log: Logger,
): Promise<void> {
  const dir = jobDir(cfg.dataDir, job.jobId);
  fs.mkdirSync(dir, { recursive: true });
  patchJob(cfg.dataDir, job.jobId, { status: "running", progress: 0.05, phase: "bundle", error: null });
  try {
    const serveUrl = await ensureBundle(cfg.root, log);
    const src = path.resolve(body.srcPath);
    if (!fs.existsSync(src)) throw new Error(`source missing: ${src}`);
    const brand = {
      id: "default",
      name: String(body.brand?.name ?? "Gopinath"),
      handle: String(body.brand?.handle ?? "@gopinath"),
      mark: String(body.brand?.mark ?? "G/"),
      colors: { primary: "#2E5BFF", accent2: "#10B981", ink: "#111827", bg: "#F6F7F9", card: "#FFFFFF" },
      fonts: { sans: "Inter", display: "Space Grotesk", mono: "JetBrains Mono" },
      logoPath: null,
      captionStyle: "karaoke",
      watermark: { enabled: true, position: "br", opacity: 0.35 },
      intro: { enabled: false, duration_s: 0.8, sting_path: null },
      outro: { enabled: false, duration_s: 1.2, sting_path: null },
      pillars: [],
      version: 1,
      active: true,
      ...(body.brand ?? {}),
    };
    const inputProps = {
      src: fileUrl(cfg.origin, src, cfg.dataDir),
      edl: body.edl,
      crop: Array.isArray(body.crop) ? body.crop : [],
      brand,
      words: Array.isArray(body.words) ? body.words : [],
    };
    patchJob(cfg.dataDir, job.jobId, { progress: 0.2, phase: "render" });
    const composition = await selectComposition({
      serveUrl,
      id: "Footage",
      inputProps,
      logLevel: "error",
    });
    const reelPath = path.join(dir, "reel.mp4");
    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      crf: 18,
      outputLocation: reelPath,
      inputProps,
      concurrency: cfg.concurrency,
      chromiumOptions: { gl: glMode() },
      logLevel: "error",
      onProgress: ({ progress }) => {
        patchJob(cfg.dataDir, job.jobId, { progress: Math.min(0.94, 0.2 + progress * 0.7), phase: "render" });
      },
    });
    const thumb = path.join(dir, "thumb.png");
    await renderStill({
      composition,
      serveUrl,
      output: thumb,
      frame: 0,
      inputProps,
      imageFormat: "png",
      chromiumOptions: { gl: glMode() },
      logLevel: "error",
    });
    const outDir = body.outDir ? path.resolve(body.outDir) : dir;
    fs.mkdirSync(outDir, { recursive: true });
    fs.copyFileSync(reelPath, path.join(outDir, "output.mp4"));
    fs.copyFileSync(thumb, path.join(outDir, "thumb.png"));
    fs.writeFileSync(path.join(outDir, "edl.json"), JSON.stringify(body.edl, null, 2));
    patchJob(cfg.dataDir, job.jobId, {
      status: "done",
      progress: 1,
      phase: "done",
      error: null,
      outputs: { reel: path.join(outDir, "output.mp4"), thumb: path.join(outDir, "thumb.png"), timeline: "", audioDir: "" },
      urls: {
        reel: `/files/jobs/${job.jobId}/reel.mp4`,
        thumb: `/files/jobs/${job.jobId}/thumb.png`,
        timeline: "",
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    log.error(err);
    patchJob(cfg.dataDir, job.jobId, { status: "error", phase: "error", error: message });
  }
}

export function queueFootage(cfg: PipelineConfig, body: FootageBody): JobRecord {
  return putJob(cfg.dataDir, {
    jobId: body.jobId,
    status: "queued",
    progress: 0,
    error: null,
    phase: "queued",
    outputs: null,
    urls: null,
  });
}
