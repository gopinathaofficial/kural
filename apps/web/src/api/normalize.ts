import type {
  CriticScore,
  Fact,
  PlatformCaptions,
  Post,
  QaReport,
  ReelDoc,
  Render,
  ResearchReport,
  RunDetail,
  RunEvent,
  RunSummary,
  Scene,
  Script,
  SettingsStatus,
  Source,
} from "./types";

const SCENE_RESERVED = new Set(["id", "type", "narration", "caption", "duration", "props"]);

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function asString(value: unknown): string | null {
  if (typeof value === "string" && value.trim() !== "") return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return null;
}

export function asNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "") {
    const n = Number(value);
    if (Number.isFinite(n)) return n;
  }
  return null;
}

export function asBoolean(value: unknown): boolean | null {
  if (typeof value === "boolean") return value;
  if (value === "true" || value === 1 || value === "1") return true;
  if (value === "false" || value === 0 || value === "0") return false;
  return null;
}

function asStringList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    const single = asString(value);
    return single ? [single] : [];
  }
  return value
    .map((item) => {
      if (typeof item === "string") return item;
      if (isRecord(item)) return asString(item.text) ?? asString(item.claim) ?? asString(item.name);
      return asString(item);
    })
    .filter((item): item is string => Boolean(item));
}

function pick(record: Record<string, unknown>, keys: string[]): unknown {
  for (const key of keys) {
    if (record[key] !== undefined && record[key] !== null) return record[key];
  }
  return undefined;
}

export function fileUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("blob:")) return path;
  if (path.startsWith("/api/")) return path;
  if (path.startsWith("/")) return path;
  const encoded = path
    .split("/")
    .filter(Boolean)
    .map((part) => encodeURIComponent(part))
    .join("/");
  return `/api/files/${encoded}`;
}

function latest<T>(items: T[]): T | null {
  return items.length > 0 ? items[items.length - 1] : null;
}

export function normalizeScene(raw: unknown, index: number): Scene {
  const record = isRecord(raw) ? raw : {};
  const props: Record<string, unknown> = {};
  if (isRecord(record.props)) Object.assign(props, record.props);
  for (const [key, value] of Object.entries(record)) {
    if (!SCENE_RESERVED.has(key)) props[key] = value;
  }
  return {
    id: asString(record.id) ?? `scene-${index + 1}`,
    type: asString(record.type) ?? "unknown",
    narration: asString(record.narration) ?? "",
    caption: asString(record.caption),
    props,
  };
}

export function sceneToDoc(scene: Scene): Record<string, unknown> {
  const out: Record<string, unknown> = {
    id: scene.id,
    type: scene.type,
    narration: scene.narration,
    ...scene.props,
  };
  if (scene.caption) out.caption = scene.caption;
  return out;
}

export function scriptToDoc(script: { meta: Record<string, unknown>; scenes: Scene[] }): ReelDoc {
  return {
    meta: script.meta,
    scenes: script.scenes.map(sceneToDoc),
  };
}

function normalizeCritic(raw: unknown): {
  scores: CriticScore[];
  average: number | null;
  notes: string[];
} {
  if (!isRecord(raw)) return { scores: [], average: null, notes: [] };

  const scores: CriticScore[] = [];
  const scoresRaw = pick(raw, ["scores", "criteria", "rubric"]);
  if (Array.isArray(scoresRaw)) {
    for (const item of scoresRaw) {
      if (!isRecord(item)) continue;
      const name = asString(item.name) ?? asString(item.criterion) ?? asString(item.id);
      const score = asNumber(item.score) ?? asNumber(item.value);
      if (name && score !== null) scores.push({ name, score });
    }
  } else if (isRecord(scoresRaw)) {
    for (const [name, value] of Object.entries(scoresRaw)) {
      const score = asNumber(value);
      if (score !== null) scores.push({ name, score });
    }
  } else {
    for (const [name, value] of Object.entries(raw)) {
      if (["average", "mean", "score", "notes", "note", "revision_notes", "passed"].includes(name)) continue;
      const score = asNumber(value);
      if (score !== null) scores.push({ name, score });
    }
  }

  const average =
    asNumber(raw.average) ??
    asNumber(raw.mean) ??
    asNumber(raw.score) ??
    (scores.length > 0 ? scores.reduce((sum, item) => sum + item.score, 0) / scores.length : null);

  const notes = [
    ...asStringList(raw.notes),
    ...asStringList(raw.note),
    ...asStringList(raw.revision_notes),
  ];

  return { scores, average, notes };
}

function emptyCaptions(): PlatformCaptions {
  return {
    youtube: { title: "", description: "" },
    instagram: { caption: "", hashtags: [] },
  };
}

export function normalizeCaptions(raw: unknown): PlatformCaptions {
  const captions = emptyCaptions();
  if (!isRecord(raw)) return captions;

  const youtube = isRecord(raw.youtube) ? raw.youtube : raw;
  const instagram = isRecord(raw.instagram) ? raw.instagram : raw;

  captions.youtube.title =
    asString(youtube.title) ?? asString(raw.youtube_title) ?? asString(raw.title) ?? "";
  captions.youtube.description =
    asString(youtube.description) ?? asString(raw.youtube_description) ?? asString(raw.description) ?? "";
  captions.instagram.caption =
    asString(instagram.caption) ?? asString(raw.instagram_caption) ?? asString(raw.caption) ?? "";

  const tags = instagram.hashtags ?? raw.hashtags ?? raw.instagram_hashtags;
  if (Array.isArray(tags)) {
    captions.instagram.hashtags = tags.map((tag) => String(tag)).filter(Boolean);
  } else if (typeof tags === "string") {
    captions.instagram.hashtags = tags
      .split(/[,\s]+/)
      .map((tag) => tag.trim())
      .filter(Boolean);
  }
  return captions;
}

export function normalizeScript(raw: unknown): Script | null {
  if (!isRecord(raw)) return null;
  const id = asString(raw.id) ?? asString(raw.script_id);
  if (!id) return null;
  const hasDoc = isRecord(raw.reel_doc) || isRecord(raw.doc) || Array.isArray(raw.scenes);
  if (!hasDoc) return null;

  const doc = isRecord(raw.reel_doc) ? raw.reel_doc : isRecord(raw.doc) ? raw.doc : raw;
  const meta = isRecord(doc.meta) ? doc.meta : isRecord(raw.meta) ? raw.meta : {};
  const scenesRaw = Array.isArray(doc.scenes) ? doc.scenes : Array.isArray(raw.scenes) ? raw.scenes : [];
  const critic = normalizeCritic(raw.critic ?? raw.critic_scores ?? raw.scores);

  return {
    id,
    version: asNumber(raw.version),
    meta,
    scenes: scenesRaw.map((scene, index) => normalizeScene(scene, index)),
    criticScores: critic.scores,
    criticAverage: critic.average,
    criticNotes: critic.notes,
    captions: normalizeCaptions(raw.captions),
    approved: asBoolean(raw.approved) ?? false,
  };
}

function normalizeQa(raw: unknown): QaReport | null {
  if (raw == null) return null;
  if (!isRecord(raw)) return { passed: asBoolean(raw), checks: [] };

  const checks: QaReport["checks"] = [];
  const list = raw.checks ?? raw.results ?? raw.items;
  if (Array.isArray(list)) {
    for (const item of list) {
      if (!isRecord(item)) continue;
      checks.push({
        name: asString(item.name) ?? asString(item.check) ?? asString(item.id) ?? "check",
        passed: asBoolean(item.passed) ?? asBoolean(item.ok) ?? asBoolean(item.pass),
        detail: asString(item.detail) ?? asString(item.message) ?? asString(item.error),
      });
    }
  } else {
    for (const [name, value] of Object.entries(raw)) {
      if (["passed", "ok", "pass", "checks", "results", "items"].includes(name)) continue;
      if (isRecord(value)) {
        checks.push({
          name,
          passed: asBoolean(value.passed) ?? asBoolean(value.ok),
          detail: asString(value.detail) ?? asString(value.message),
        });
      } else if (typeof value === "boolean") {
        checks.push({ name, passed: value, detail: null });
      } else if (typeof value === "string" || typeof value === "number") {
        checks.push({ name, passed: null, detail: String(value) });
      }
    }
  }

  return {
    passed: asBoolean(raw.passed) ?? asBoolean(raw.ok) ?? asBoolean(raw.pass),
    checks,
  };
}

export function normalizeRender(raw: unknown, resolveFile: (path: string | null) => string | null): Render | null {
  if (!isRecord(raw)) return null;
  const id = asString(raw.id) ?? asString(raw.render_id);
  if (!id) return null;
  const mp4Path = asString(raw.mp4_url) ?? asString(raw.mp4_path) ?? asString(raw.video_url) ?? asString(raw.output_path);
  const thumbPath = asString(raw.thumb_url) ?? asString(raw.thumb_path) ?? asString(raw.thumbnail_url);
  return {
    id,
    scriptId: asString(raw.script_id),
    status: asString(raw.status) ?? "unknown",
    progress: asNumber(raw.progress),
    mp4Url: resolveFile(mp4Path),
    thumbUrl: resolveFile(thumbPath),
    qa: normalizeQa(raw.qa ?? raw.qa_report),
  };
}

function normalizeSource(raw: unknown, index: number): Source | null {
  if (!isRecord(raw)) return null;
  const url = asString(raw.url) ?? "";
  let domain = asString(raw.domain);
  if (!domain && url) {
    try {
      domain = new URL(url).hostname;
    } catch {
      domain = null;
    }
  }
  return {
    id: asString(raw.id) ?? "",
    publishedAt: asString(raw.published_at),
    retrievedAt: asString(raw.retrieved_at),
    url,
    title: asString(raw.title) ?? (url || `Source ${index + 1}`),
    domain: domain ?? "unknown",
    score: asNumber(raw.score) ?? asNumber(raw.domain_score) ?? asNumber(raw.domainScore),
    scoreRationale: asString(raw.score_rationale) ?? asString(raw.scoreRationale) ?? asString(raw.rationale)
      ?? asString(raw.score_reason) ?? asString(raw.reason),
    excerpt: asString(raw.excerpt) ?? asString(raw.snippet),
    sourceType: asString(raw.source_type) ?? asString(raw.sourceType) ?? "web",
    engagement: isRecord(raw.engagement)
      ? Object.fromEntries(
          Object.entries(raw.engagement).map(([key, value]) => [key, asNumber(value) ?? 0]),
        )
      : null,
  };
}

function normalizeFact(raw: unknown, index: number): Fact | null {
  if (typeof raw === "string") {
    return { id: `fact-${index + 1}`, claim: raw, support: "unknown", sourceIds: [] };
  }
  if (!isRecord(raw)) return null;
  const claim = asString(raw.claim) ?? asString(raw.text) ?? asString(raw.fact) ?? asString(raw.statement);
  if (!claim) return null;
  const sourceIds = asStringList(raw.source_ids ?? raw.sourceIds ?? raw.sources);
  return {
    id: asString(raw.id) ?? `fact-${index + 1}`,
    claim,
    support: (asString(raw.support) ?? asString(raw.status) ?? asString(raw.verdict) ?? asString(raw.label) ?? "unknown").toLowerCase(),
    sourceIds,
  };
}

export function normalizeReport(raw: unknown): ResearchReport | null {
  if (raw == null) return null;
  if (typeof raw === "string") {
    return { summary: raw, facts: [], misconceptions: [], analogies: [], openGaps: [] };
  }
  if (!isRecord(raw)) return null;
  const factsRaw = raw.key_facts ?? raw.facts ?? raw.keyFacts;
  const facts = Array.isArray(factsRaw)
    ? factsRaw.map((item, index) => normalizeFact(item, index)).filter((item): item is Fact => item !== null)
    : [];
  return {
    summary: asString(raw.summary) ?? asString(raw.report) ?? asString(raw.text),
    facts,
    misconceptions: asStringList(raw.misconceptions),
    analogies: asStringList(raw.analogies),
    openGaps: asStringList(raw.open_gaps ?? raw.openGaps ?? raw.gaps),
  };
}

function normalizePost(raw: unknown, index: number): Post | null {
  if (!isRecord(raw)) return null;
  return {
    id: asString(raw.id) ?? `post-${index + 1}`,
    platform: asString(raw.platform) ?? "unknown",
    status: asString(raw.status) ?? "unknown",
    url: asString(raw.url) ?? asString(raw.external_url),
    scheduledAt: asString(raw.scheduled_at) ?? asString(raw.scheduledAt),
    error: asString(raw.error),
  };
}

function thumbFromRun(record: Record<string, unknown>, resolveFile: (path: string | null) => string | null): string | null {
  const direct =
    asString(record.thumb_url) ??
    asString(record.thumbnail_url) ??
    asString(record.thumb_path) ??
    asString(record.thumbnail);
  if (direct) return resolveFile(direct);
  const renders = Array.isArray(record.renders) ? record.renders : [];
  const render = latest(renders);
  if (isRecord(render)) {
    return resolveFile(asString(render.thumb_url) ?? asString(render.thumb_path) ?? asString(render.thumbnail_url));
  }
  return null;
}

export function normalizeRunSummary(
  raw: unknown,
  resolveFile: (path: string | null) => string | null = fileUrl,
): RunSummary | null {
  if (!isRecord(raw)) return null;
  const id = asString(raw.id) ?? asString(raw.run_id);
  if (!id) return null;
  const brief = isRecord(raw.brief) ? raw.brief : {};
  return {
    id,
    topic: asString(raw.topic) ?? asString(brief.topic) ?? "Untitled run",
    status: asString(raw.status) ?? "unknown",
    costUsd: asNumber(raw.cost_usd) ?? asNumber(raw.costUsd) ?? asNumber(raw.cost),
    createdAt: asString(raw.created_at) ?? asString(raw.createdAt),
    thumbUrl: thumbFromRun(raw, resolveFile),
  };
}

export function normalizeRunList(
  raw: unknown,
  resolveFile: (path: string | null) => string | null = fileUrl,
): RunSummary[] {
  const list = Array.isArray(raw)
    ? raw
    : isRecord(raw) && Array.isArray(raw.runs)
      ? raw.runs
      : isRecord(raw) && Array.isArray(raw.items)
        ? raw.items
        : [];
  return list
    .map((item) => normalizeRunSummary(item, resolveFile))
    .filter((item): item is RunSummary => item !== null);
}

export function normalizeRunDetail(
  raw: unknown,
  resolveFile: (path: string | null) => string | null = fileUrl,
): RunDetail {
  if (!isRecord(raw)) {
    throw new Error("Run payload is not an object");
  }
  const summary = normalizeRunSummary(raw, resolveFile);
  if (!summary) throw new Error("Run payload is missing an id");

  const briefRaw = isRecord(raw.brief) ? raw.brief : {};
  const scripts = Array.isArray(raw.scripts) ? raw.scripts : raw.script ? [raw.script] : [];
  const renders = Array.isArray(raw.renders) ? raw.renders : raw.render ? [raw.render] : [];
  const sourcesRaw = Array.isArray(raw.sources) ? raw.sources : [];
  const postsRaw = Array.isArray(raw.posts) ? raw.posts : [];

  const scriptRows = scripts.map(normalizeScript).filter((item): item is Script => item !== null);
  const renderRows = renders.map((item) => normalizeRender(item, resolveFile)).filter((item): item is Render => item !== null);
  const script = scriptRows.length === 1 ? scriptRows[0] : null;
  const render = renderRows.length === 1 ? renderRows[0] : null;

  return {
    ...summary,
    projectId: asString(raw.project_id),
    error: asString(raw.error),
    scripts: scriptRows,
    renders: renderRows,
    thumbUrl: summary.thumbUrl ?? render?.thumbUrl ?? null,
    brief: {
      topic: asString(briefRaw.topic) ?? summary.topic,
      audience: asString(briefRaw.audience) ?? asString(raw.audience),
      angle: asString(briefRaw.angle) ?? asString(raw.angle),
      targetSeconds: asNumber(briefRaw.target_seconds) ?? asNumber(raw.target_seconds),
      autoApprove: asBoolean(briefRaw.auto_approve) ?? asBoolean(raw.auto_approve),
    },
    report: normalizeReport(raw.report),
    sources: sourcesRaw
      .map((item, index) => normalizeSource(item, index))
      .filter((item): item is Source => item !== null),
    script,
    render,
    posts: postsRaw
      .map((item, index) => normalizePost(item, index))
      .filter((item): item is Post => item !== null),
  };
}

export function normalizeEvent(raw: unknown, fallbackType = "log"): RunEvent {
  const record = isRecord(raw) ? raw : { message: String(raw ?? "") };
  const nested = isRecord(record.data) ? record.data : {};
  const type =
    asString(record.type) ??
    asString(record.event) ??
    asString(nested.type) ??
    fallbackType;
  const node =
    asString(record.node) ??
    asString(record.name) ??
    asString(record.langgraph_node) ??
    asString(nested.node) ??
    asString(nested.name);
  const message =
    asString(record.message) ??
    asString(record.log) ??
    asString(record.detail) ??
    asString(nested.message) ??
    asString(nested.chunk);
  return {
    id: asString(record.id) ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    ts: asString(record.ts) ?? asString(record.timestamp) ?? asString(record.created_at) ?? new Date().toISOString(),
    type,
    node,
    message,
    progress: asNumber(record.progress) ?? asNumber(nested.progress),
    status: asString(record.status) ?? asString(nested.status),
  };
}

function serviceFlag(value: unknown): boolean | null {
  const direct = asBoolean(value);
  if (direct !== null) return direct;
  if (!isRecord(value)) return null;
  return (
    asBoolean(value.ok) ??
    asBoolean(value.connected) ??
    asBoolean(value.healthy) ??
    asBoolean(value.ready) ??
    asBoolean(value.configured)
  );
}

export function normalizeSettings(raw: unknown): SettingsStatus {
  const record = isRecord(raw) ? raw : {};
  const defaults = isRecord(record.defaults) ? record.defaults : record;
  return {
    deepseek: serviceFlag(pick(record, ["deepseek", "deepseek_ok", "deepseek_key_ok", "deepseekKeyOk"])),
    searxng: serviceFlag(pick(record, ["searxng", "searxng_ok", "searxngOk"])),
    renderer: serviceFlag(pick(record, ["renderer", "renderer_ok", "rendererOk"])),
    youtube: serviceFlag(pick(record, ["youtube", "youtube_connected", "yt_connected", "yt", "youtubeConnected"])),
    instagram: serviceFlag(
      pick(record, ["instagram", "instagram_connected", "ig_connected", "ig", "instagramConnected"]),
    ),
    brand: asString(defaults.brand) ?? asString(record.brand),
    handle: asString(defaults.handle) ?? asString(record.handle),
    voice: asString(defaults.voice) ?? asString(record.voice),
  };
}

export function normalizePublishResult(raw: unknown): {
  dryRun: boolean;
  posts: Post[];
  message: string;
} {
  const record = isRecord(raw) ? raw : {};
  const postsRaw = Array.isArray(record.posts) ? record.posts : Array.isArray(raw) ? raw : [];
  const posts = postsRaw
    .map((item, index) => normalizePost(item, index))
    .filter((item): item is Post => item !== null);
  const dryRun =
    asBoolean(record.dry_run) ??
    asBoolean(record.dryRun) ??
    posts.some((post) => post.status.toLowerCase().includes("dry"));
  const message =
    asString(record.message) ??
    (dryRun ? "Dry-run publish succeeded" : posts.length > 0 ? "Publish submitted" : "Publish request accepted");
  return { dryRun: Boolean(dryRun), posts, message };
}

export function extractRunId(raw: unknown): string | null {
  if (typeof raw === "string") return raw;
  if (!isRecord(raw)) return null;
  return asString(raw.run_id) ?? asString(raw.runId) ?? asString(raw.id) ?? (isRecord(raw.run) ? asString(raw.run.id) : null);
}
