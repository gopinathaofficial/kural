import fs from "node:fs";
import path from "node:path";
import Fastify from "fastify";
import { PATTERN_CATALOG, assertCatalogMatchesPatterns } from "./catalog";
import {
  assertJobId,
  getJob,
  jobDir,
  loadJobFromDisk,
  putJob,
  type JobRecord,
} from "./jobs";
import { enqueue, ensureBundle, getBundleState, renderJobStill, runRenderJob } from "./pipeline";
import { validateReelDoc, type ReelDoc } from "./schema";
import { queueFootage, runFootageJob, type FootageBody } from "./footage";
// --- ws:E ---
import { assemblePdf, renderStillBatch, type StillItem } from "./posts";
// --- end ws:E ---

const PORT = Number(process.env.RENDERER_PORT ?? 3100);
const HOST = process.env.RENDERER_HOST ?? "0.0.0.0";
const DATA_DIR = process.env.DATA_DIR ?? "/data";
const ROOT = process.env.RENDERER_ROOT ?? process.cwd();
const ORIGIN = process.env.RENDERER_ORIGIN ?? `http://127.0.0.1:${PORT}`;
const CONCURRENCY = Math.max(1, Number(process.env.RENDER_CONCURRENCY ?? 2) || 2);

const app = Fastify({ logger: true, bodyLimit: 2 * 1024 * 1024 });

const MIME: Record<string, string> = {
  ".mp4": "video/mp4",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".wav": "audio/wav",
  ".json": "application/json",
};

// Three.js loads textures through CORS-enabled image requests from the bundle's origin.
app.addHook("onSend", async (req, reply) => {
  if (req.url.startsWith("/files/")) reply.header("Access-Control-Allow-Origin", "*");
});

function httpError(statusCode: number, message: string) {
  return Object.assign(new Error(message), { statusCode });
}

app.setErrorHandler((err, _req, reply) => {
  const status = typeof (err as { statusCode?: number }).statusCode === "number"
    ? (err as { statusCode: number }).statusCode
    : 500;
  const message = err instanceof Error ? err.message : String(err);
  reply.code(status).send({ error: message });
});

app.get("/health", async () => {
  const bundle = getBundleState();
  return { status: "ok", dataDir: DATA_DIR, bundleReady: bundle.ready, bundleError: bundle.error };
});

app.get("/patterns", async () => ({ patterns: PATTERN_CATALOG }));

app.post("/render", async (req, reply) => {
  const body = (req.body ?? {}) as { jobId?: string; doc?: ReelDoc };
  if (!body.jobId || typeof body.jobId !== "string") throw httpError(400, "jobId is required");
  assertJobId(body.jobId);
  if (!body.doc) throw httpError(400, "doc is required");

  const errors = validateReelDoc(ROOT, body.doc, app.log);
  if (errors.length) throw httpError(400, `invalid reel doc: ${errors.join("; ")}`);

  const existing = getJob(body.jobId);
  if (existing && (existing.status === "queued" || existing.status === "running")) {
    throw httpError(409, `job ${body.jobId} is already ${existing.status}`);
  }

  const job: JobRecord = putJob(DATA_DIR, {
    jobId: body.jobId,
    status: "queued",
    progress: 0,
    error: null,
    phase: "queued",
    outputs: null,
    urls: null,
  });

  const cfg = { root: ROOT, dataDir: DATA_DIR, origin: ORIGIN, concurrency: CONCURRENCY };
  void enqueue(() => runRenderJob(cfg, job, body.doc as ReelDoc, app.log));

  return reply.code(202).send({ jobId: job.jobId, status: "queued", progress: 0 });
});

app.get("/render/:jobId", async (req) => {
  const { jobId } = req.params as { jobId: string };
  assertJobId(jobId);
  const job = getJob(jobId) ?? loadJobFromDisk(DATA_DIR, jobId);
  if (!job) throw httpError(404, `unknown job ${jobId}`);
  return job;
});

app.post("/render/footage", async (req, reply) => {
  const body = (req.body ?? {}) as FootageBody;
  if (!body.jobId || typeof body.jobId !== "string") throw httpError(400, "jobId is required");
  assertJobId(body.jobId);
  if (!body.edl) throw httpError(400, "edl is required");
  if (!body.srcPath || typeof body.srcPath !== "string") throw httpError(400, "srcPath is required");
  const existing = getJob(body.jobId);
  if (existing && (existing.status === "queued" || existing.status === "running")) {
    throw httpError(409, `job ${body.jobId} is already ${existing.status}`);
  }
  const job = queueFootage({ root: ROOT, dataDir: DATA_DIR, origin: ORIGIN, concurrency: CONCURRENCY }, body);
  const cfg = { root: ROOT, dataDir: DATA_DIR, origin: ORIGIN, concurrency: CONCURRENCY };
  void enqueue(() => runFootageJob(cfg, job, body, app.log));
  return reply.code(202).send({ jobId: job.jobId, status: "queued", progress: 0 });
});

app.get("/files/data/*", async (req, reply) => {
  const rel = String((req.params as { "*": string })["*"] ?? "");
  if (!rel || rel.includes("\0")) throw httpError(400, "invalid path");
  const root = path.resolve(DATA_DIR);
  const abs = path.resolve(root, rel);
  if (abs !== root && !abs.startsWith(root + path.sep)) throw httpError(403, "path escapes data dir");
  if (!fs.existsSync(abs) || !fs.statSync(abs).isFile()) throw httpError(404, "file not found");
  const type = MIME[path.extname(abs).toLowerCase()] ?? "application/octet-stream";
  return reply.type(type).send(fs.createReadStream(abs));
});

app.post("/still", async (req) => {
  const body = (req.body ?? {}) as { jobId?: string; frame?: number };
  if (!body.jobId || typeof body.jobId !== "string") throw httpError(400, "jobId is required");
  assertJobId(body.jobId);
  if (typeof body.frame !== "number") throw httpError(400, "frame is required");
  const cfg = { root: ROOT, dataDir: DATA_DIR, origin: ORIGIN, concurrency: CONCURRENCY };
  return enqueue(() => renderJobStill(cfg, body.jobId as string, body.frame as number, app.log));
});

// --- ws:E ---
app.post("/still/batch", async (req) => {
  const body = (req.body ?? {}) as { jobId?: string; composition?: string; items?: StillItem[] };
  if (!body.jobId || typeof body.jobId !== "string") throw httpError(400, "jobId is required");
  assertJobId(body.jobId);
  const composition = body.composition || "Slide";
  const items = Array.isArray(body.items) ? body.items : [];
  if (!items.length) throw httpError(400, "items is required");
  const files = await renderStillBatch(ROOT, composition, items, app.log);
  return { files };
});

app.post("/pdf", async (req) => {
  const body = (req.body ?? {}) as { jobId?: string; pages?: string[]; out?: string };
  if (!body.jobId || typeof body.jobId !== "string") throw httpError(400, "jobId is required");
  if (!Array.isArray(body.pages) || !body.pages.length) throw httpError(400, "pages is required");
  if (!body.out || typeof body.out !== "string") throw httpError(400, "out is required");
  return assemblePdf(body.pages, body.out);
});
// --- end ws:E ---

app.get("/files/jobs/:jobId/*", async (req, reply) => {
  const { jobId } = req.params as { jobId: string; "*": string };
  assertJobId(jobId);
  const rel = String((req.params as { "*": string })["*"] ?? "");
  if (!rel || rel.includes("\0")) throw httpError(400, "invalid path");
  const root = path.resolve(jobDir(DATA_DIR, jobId));
  const abs = path.resolve(root, rel);
  if (abs !== root && !abs.startsWith(root + path.sep)) throw httpError(403, "path escapes job dir");
  if (!fs.existsSync(abs) || !fs.statSync(abs).isFile()) throw httpError(404, "file not found");
  const type = MIME[path.extname(abs).toLowerCase()] ?? "application/octet-stream";
  return reply.type(type).send(fs.createReadStream(abs));
});

async function main() {
  assertCatalogMatchesPatterns(ROOT);
  fs.mkdirSync(path.join(DATA_DIR, "jobs"), { recursive: true });

  await app.listen({ port: PORT, host: HOST });
  app.log.info(`renderer listening on ${HOST}:${PORT}, origin ${ORIGIN}, concurrency ${CONCURRENCY}`);

  void ensureBundle(ROOT, app.log).catch((err) => {
    app.log.error(err);
  });
}

main().catch((err) => {
  app.log.error(err);
  process.exit(1);
});
