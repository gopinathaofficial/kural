/**
 * In-memory fake API for VITE_USE_FIXTURES=1 and ?fixtures=1.
 *
 * Contract the real API should match (prefix /api):
 * - POST /runs {topic, audience, angle, target_seconds, auto_approve} -> {run_id}
 * - GET /runs -> Run[] or {runs: Run[]}
 * - GET /runs/:id -> {id, topic, status, brief, cost_usd, created_at, report, sources, scripts, renders, posts}
 * - GET /runs/:id/events -> SSE JSON events {id, ts, type, node, message, progress?, status?}
 * - POST /runs/:id/resume {action, payload?}
 * - PUT /scripts/:id  body is the ReelDoc {meta, scenes}
 * - POST /scripts/:id/scenes/:sceneId/regenerate {instruction} -> script
 * - POST /scripts/:id/render
 * - POST /renders/:id/publish {platforms, scheduled_at, captions}
 * - GET /settings/status, PATCH /settings, POST /auth/instagram/token
 * - GET /files/:path for mp4 and thumb
 *
 * Nested GET /runs/:id shapes used here:
 * report.key_facts[].{claim, support, source_ids}
 * sources[].{id, url, title, domain, score, excerpt}
 * scripts[].{id, version, reel_doc:{meta, scenes}, critic:{average, scores, notes}, captions, approved}
 * scenes are flat: {id, type, narration, caption?, ...pattern props}
 * renders[].{id, script_id, status, progress, mp4_path, thumb_path, qa:{passed, checks:[{name, passed, detail}]}}
 * captions.{youtube:{title, description}, instagram:{caption, hashtags}}
 */
import { normalizeRunDetail, normalizeRunList, normalizeScript } from "./normalize";
import {
  ApiError,
  type ConnectionStatus,
  type CreateRunInput,
  type KuralClient,
  type PlatformCaptions,
  type PublishInput,
  type ReelDoc,
  type RunEvent,
} from "./types";

type FixtureRun = {
  id: string;
  topic: string;
  status: string;
  cost_usd: number;
  created_at: string;
  brief: {
    topic: string;
    audience: string;
    angle: string;
    target_seconds: number;
    auto_approve: boolean;
  };
  report: unknown;
  sources: unknown[];
  scripts: unknown[];
  renders: unknown[];
  posts: unknown[];
};

type Listener = (event: RunEvent) => void;

const runs = new Map<string, FixtureRun>();
const eventLog = new Map<string, RunEvent[]>();
const listeners = new Map<string, Set<Listener>>();

const settings = {
  deepseek: true,
  searxng: true,
  renderer: true,
  youtube: false,
  instagram: false,
  brand: "Gopinath",
  handle: "@gopinath",
  voice: "am_michael",
};

function now(): string {
  return new Date().toISOString();
}

function uid(prefix: string): string {
  return `${prefix}_${crypto.randomUUID().slice(0, 8)}`;
}

function fixtureFile(path: string | null): string | null {
  if (!path) return null;
  if (path.includes("thumb") || path.endsWith(".png")) return "/sample-thumb.png";
  return "/sample.mp4";
}

function emit(runId: string, partial: Omit<RunEvent, "id" | "ts"> & { ts?: string }): void {
  const event: RunEvent = {
    id: uid("evt"),
    ts: partial.ts ?? now(),
    type: partial.type,
    node: partial.node,
    message: partial.message,
    progress: partial.progress,
    status: partial.status,
  };
  const log = eventLog.get(runId) ?? [];
  log.push(event);
  eventLog.set(runId, log);
  for (const listener of listeners.get(runId) ?? []) listener(event);
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function sampleCaptions(topic: string): PlatformCaptions {
  return {
    youtube: {
      title: `${topic} #shorts`,
      description: `A short explainer on ${topic}. Sources listed in the research tab.`,
    },
    instagram: {
      caption: `${topic} — save this for your next interview.`,
      hashtags: ["#tech", "#coding", "#systemdesign", "#interview", "#shorts"],
    },
  };
}

function sampleScript(runId: string, topic: string) {
  const scriptId = uid("scr");
  return {
    id: scriptId,
    run_id: runId,
    version: 1,
    approved: false,
    critic: {
      average: 8.3,
      scores: {
        hook_strength: 8,
        technical_accuracy: 9,
        clarity: 8,
        pacing: 8,
        visual_variety: 8,
        cta: 9,
      },
      notes: ["Hook is specific.", "Keep the gotcha scene short."],
    },
    captions: sampleCaptions(topic),
    reel_doc: {
      meta: {
        slug: "fixture-reel",
        brand: settings.brand,
        handle: settings.handle,
        category: "TECH",
        title: topic,
        hashtags: ["#tech", "#shorts"],
        voice: settings.voice,
        speed: 1.1,
      },
      scenes: [
        {
          id: "title",
          type: "title",
          narration: `${topic}? Here is the short version.`,
          eyebrow: "TECH EXPLAINED",
          headline: topic,
          sub: "a 45 second mental model",
        },
        {
          id: "problem",
          type: "keypoint",
          narration: "Most explanations skip the part that actually fails in production.",
          headline: "The usual miss",
        },
        {
          id: "core",
          type: "process",
          narration: "Walk the mechanism one step at a time, then name the invariant.",
          steps: ["input", "transform", "check"],
        },
        {
          id: "gotcha",
          type: "bullets",
          narration: "The gotcha is the edge case interviewers ask after the happy path.",
          items: ["empty input", "collision", "timeout"],
        },
        {
          id: "cta",
          type: "cta",
          narration: "Follow for more simple tech recipes.",
          headline: "Follow for more",
        },
      ],
    },
  };
}

function sampleReport(topic: string) {
  return {
    summary: `${topic} is easiest to remember as a small set of invariants, one worked example, and the failure mode that shows up in interviews.`,
    key_facts: [
      {
        id: "f1",
        claim: "The core mechanism can be stated as one invariant plus one worked example.",
        support: "supported",
        source_ids: ["s1", "s2"],
      },
      {
        id: "f2",
        claim: "A common tutorial shortcut hides the collision or retry path.",
        support: "weak",
        source_ids: ["s2"],
      },
      {
        id: "f3",
        claim: "An unsourced performance number claimed a 10x win.",
        support: "unsupported",
        source_ids: [],
      },
    ],
    misconceptions: ["Memorizing the API is the same as understanding the invariant."],
    analogies: ["Treat the structure like a labeled shelf, not a pile."],
    open_gaps: [],
  };
}

function sampleSources() {
  return [
    {
      id: "s1",
      url: "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
      title: "MDN JavaScript reference",
      domain: "developer.mozilla.org",
      score: 0.94,
      excerpt: "Primary language documentation.",
    },
    {
      id: "s2",
      url: "https://github.com/example/notes",
      title: "Engineering notes",
      domain: "github.com",
      score: 0.81,
      excerpt: "Worked example and edge cases.",
    },
  ];
}

async function runResearch(run: FixtureRun): Promise<void> {
  const steps: Array<{ status: string; node: string; message: string }> = [
    { status: "researching", node: "intake", message: "Normalized the brief" },
    { status: "researching", node: "planner", message: "Wrote sub-questions" },
    { status: "researching", node: "researcher", message: "Fetched and ranked sources" },
    { status: "researching", node: "synthesizer", message: "Compressed notes into a report" },
    { status: "researching", node: "fact_checker", message: "Marked fact support" },
    { status: "scripting", node: "hook_generator", message: "Selected a hook" },
    { status: "scripting", node: "script_writer", message: "Wrote scene narration" },
    { status: "scripting", node: "scene_director", message: "Mapped scenes to patterns" },
    { status: "scripting", node: "critic", message: "Scored the script" },
  ];

  for (const step of steps) {
    run.status = step.status;
    emit(run.id, { type: "node_start", node: step.node, message: `${step.node} started`, progress: null, status: step.status });
    await wait(70);
    emit(run.id, { type: "node_end", node: step.node, message: step.message, progress: null, status: step.status });
    await wait(40);
  }

  run.cost_usd = 0.0184;
  run.report = sampleReport(run.topic);
  run.sources = sampleSources();
  run.scripts = [sampleScript(run.id, run.topic)];

  if (run.brief.auto_approve) {
    await finishRender(run);
    return;
  }

  run.status = "awaiting_script_approval";
  emit(run.id, {
    type: "status",
    node: "approve_script",
    message: "Paused for script approval",
    progress: null,
    status: run.status,
  });
}

async function finishRender(run: FixtureRun): Promise<void> {
  const script = run.scripts[run.scripts.length - 1] as { id: string } | undefined;
  run.status = "rendering";
  emit(run.id, { type: "node_start", node: "render", message: "Render started", progress: 0.1, status: run.status });
  await wait(80);
  run.status = "qa";
  emit(run.id, { type: "progress", node: "qa", message: "QA checks running", progress: 0.8, status: run.status });
  await wait(60);
  const renderId = uid("rnd");
  run.renders = [
    {
      id: renderId,
      script_id: script?.id ?? null,
      status: "done",
      progress: 1,
      mp4_path: `jobs/${run.id}/reel.mp4`,
      thumb_path: `jobs/${run.id}/thumb.png`,
      qa: {
        passed: true,
        checks: [
          { name: "resolution", passed: true, detail: "1080x1920" },
          { name: "duration", passed: true, detail: "within target window" },
          { name: "loudness", passed: true, detail: "-14 LUFS" },
          { name: "captions", passed: true, detail: "coverage ok" },
        ],
      },
    },
  ];
  run.status = "awaiting_publish_approval";
  emit(run.id, {
    type: "status",
    node: "approve_publish",
    message: "Render ready; paused for publish approval",
    progress: 1,
    status: run.status,
  });
}

function requireRun(id: string): FixtureRun {
  const run = runs.get(id);
  if (!run) throw new ApiError(404, `Run ${id} not found`);
  return run;
}

function findScript(scriptId: string): { run: FixtureRun; script: Record<string, unknown> } {
  for (const run of runs.values()) {
    for (const item of run.scripts) {
      if (item && typeof item === "object" && (item as { id?: string }).id === scriptId) {
        return { run, script: item as Record<string, unknown> };
      }
    }
  }
  throw new ApiError(404, `Script ${scriptId} not found`);
}

function findRender(renderId: string): { run: FixtureRun; render: Record<string, unknown> } {
  for (const run of runs.values()) {
    for (const item of run.renders) {
      if (item && typeof item === "object" && (item as { id?: string }).id === renderId) {
        return { run, render: item as Record<string, unknown> };
      }
    }
  }
  throw new ApiError(404, `Render ${renderId} not found`);
}

function currentScriptPayload(script: Record<string, unknown>) {
  const normalized = normalizeScript(script);
  if (!normalized) throw new ApiError(500, "Fixture script is invalid");
  return normalized;
}

export function createFixtureClient(): KuralClient {
  return {
    youtubeStartUrl: "/api/auth/youtube/start",

    async listRuns() {
      const list = [...runs.values()].sort((a, b) => b.created_at.localeCompare(a.created_at));
      return normalizeRunList(list, fixtureFile);
    },

    async createRun(input: CreateRunInput) {
      if (!input.topic.trim()) throw new ApiError(422, "topic is required");
      const id = uid("run");
      const run: FixtureRun = {
        id,
        topic: input.topic.trim(),
        status: "queued",
        cost_usd: 0,
        created_at: now(),
        brief: {
          topic: input.topic.trim(),
          audience: input.audience,
          angle: input.angle,
          target_seconds: input.target_seconds,
          auto_approve: input.auto_approve,
        },
        report: null,
        sources: [],
        scripts: [],
        renders: [],
        posts: [],
      };
      runs.set(id, run);
      eventLog.set(id, []);
      emit(id, { type: "status", node: "intake", message: "Run queued", progress: null, status: "queued" });
      void runResearch(run);
      return { runId: id };
    },

    async getRun(id: string) {
      return normalizeRunDetail(requireRun(id), fixtureFile);
    },

    subscribeEvents(runId, onEvent, onConnection) {
      onConnection("connecting");
      const set = listeners.get(runId) ?? new Set<Listener>();
      set.add(onEvent);
      listeners.set(runId, set);
      queueMicrotask(() => {
        onConnection("open" satisfies ConnectionStatus);
        for (const event of eventLog.get(runId) ?? []) onEvent(event);
      });
      return () => {
        set.delete(onEvent);
        onConnection("closed");
      };
    },

    async saveScript(scriptId: string, doc: ReelDoc) {
      const { script } = findScript(scriptId);
      script.reel_doc = doc;
      script.version = Number(script.version ?? 1) + 1;
      return currentScriptPayload(script);
    },

    async regenerateScene(scriptId: string, sceneId: string, instruction: string) {
      const { script } = findScript(scriptId);
      const doc = script.reel_doc as ReelDoc;
      const scene = doc.scenes.find((item) => item.id === sceneId);
      if (!scene) throw new ApiError(404, `Scene ${sceneId} not found`);
      const base = typeof scene.narration === "string" ? scene.narration : "";
      scene.narration = `${base} (${instruction.trim() || "regenerated"})`.trim();
      script.version = Number(script.version ?? 1) + 1;
      return currentScriptPayload(script);
    },

    async resume(runId: string, action: string) {
      const run = requireRun(runId);
      if (action !== "approve") {
        emit(runId, { type: "log", node: "resume", message: `Resume action ${action}`, progress: null, status: run.status });
        return;
      }
      if (run.status === "awaiting_script_approval") {
        const script = run.scripts[run.scripts.length - 1] as Record<string, unknown> | undefined;
        if (script) script.approved = true;
        emit(runId, { type: "status", node: "approve_script", message: "Script approved", progress: null, status: "rendering" });
        await finishRender(run);
        return;
      }
      if (run.status === "awaiting_publish_approval") {
        run.status = "awaiting_publish_approval";
      }
    },

    async renderScript(scriptId: string) {
      const { run } = findScript(scriptId);
      await finishRender(run);
    },

    async publish(renderId: string, input: PublishInput) {
      const { run } = findRender(renderId);
      run.status = "publishing";
      emit(run.id, { type: "node_start", node: "publish", message: "Dry-run publish", progress: null, status: run.status });
      await wait(50);
      const posts = input.platforms.map((platform) => ({
        id: uid("post"),
        render_id: renderId,
        platform,
        status: "dry_run",
        url: null,
        scheduled_at: input.scheduled_at,
        error: null,
      }));
      run.posts = posts;
      run.status = "done";
      emit(run.id, {
        type: "status",
        node: "publish",
        message: "Dry-run publish succeeded",
        progress: 1,
        status: "done",
      });
      return {
        dryRun: true,
        posts: posts.map((post) => ({
          id: post.id,
          platform: post.platform,
          status: post.status,
          url: post.url,
          scheduledAt: post.scheduled_at,
          error: post.error,
        })),
        message: "Dry-run publish succeeded",
      };
    },

    async getSettings() {
      return { ...settings };
    },

    async saveSettings(input) {
      settings.brand = input.brand;
      settings.handle = input.handle;
      settings.voice = input.voice;
    },

    async saveInstagramToken(token: string) {
      if (!token.trim()) throw new ApiError(422, "token is required");
      settings.instagram = true;
    },
  };
}

const STUDIO_LIST_PATHS = [
  "/api/jobs",
  "/api/notifications",
  "/api/brand",
  "/api/ideas",
  "/api/connectors",
  "/api/browser",
  "/api/voice",
  "/api/media",
  "/api/edits",
  "/api/projects",
  "/api/assets",
  "/api/posts",
  "/api/kb",
  "/api/calendar",
  "/api/accounts",
  "/api/analytics",
  "/api/inbox",
  "/api/copilot",
];

export function installFixtureFetch(): void {
  const original = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const path = url.startsWith("http") ? new URL(url).pathname : url.split("?")[0];
    if (STUDIO_LIST_PATHS.includes(path)) {
      return new Response("[]", { status: 200, headers: { "Content-Type": "application/json" } });
    }
    return original(input, init);
  };
}
