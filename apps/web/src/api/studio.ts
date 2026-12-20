import { queryOptions } from "@tanstack/react-query";
import { getClient } from "./client";
import type {
  AccountOut,
  AnalyticsSyncOut,
  AssetOut,
  BriefOut,
  CalendarOut,
  CapabilitiesOut,
  DeliveryOut,
  EditOut,
  EditRenderOut,
  HealthReadyOut,
  IdeaOut,
  InboxItemOut,
  JobEventOut,
  JobOut,
  KnowledgeDocOut,
  MediaOut,
  ProjectDetailOut,
  ProjectMediaOut,
  ProjectOut,
  ResearchPage as ResearchPageContract,
  ResearchSummary,
  ScriptOut,
  VersionOut,
  VoiceDependentOut,
  VoiceProfileOut,
  VoiceSampleOut,
} from "./generated";
import { request } from "./http";
import { isRecord } from "./normalize";
import { ApiError } from "./types";

export type Idea = IdeaOut;
export type Brief = BriefOut;
export type Project = ProjectOut;
export type ProjectDetail = ProjectDetailOut;
export type Version = VersionOut;
export type Asset = AssetOut;
export type ResearchRow = ResearchSummary;
export type ResearchPage = ResearchPageContract;
export type Job = JobOut;
export type JobEvent = JobEventOut;
export type MediaItem = MediaOut;
export type ProjectMedia = ProjectMediaOut;
export type Capabilities = CapabilitiesOut;
export type HealthReady = HealthReadyOut;
export type Account = AccountOut;
export type VoiceSample = VoiceSampleOut;
export type VoiceDependent = VoiceDependentOut;
export type VoiceProfile = VoiceProfileOut;
export type InboxItem = InboxItemOut;
export type CalPost = DeliveryOut;
export type KnowledgeDoc = KnowledgeDocOut;
export type AnalyticsSync = AnalyticsSyncOut;
export type EditRender = EditRenderOut;
export type QueueRow = DeliveryOut;
type CalendarPayload = CalendarOut;
type ScriptRecord = ScriptOut;
type EditRow = EditOut;

async function read<T>(path: string, init?: RequestInit): Promise<T> {
  // Bound data reads, not writes: a timed-out mutation might already have committed.
  const signal = (init?.method ?? "GET") === "GET" ? AbortSignal.timeout(15_000) : undefined;
  const value = await request(path, { signal, ...init }).catch((error: unknown) => {
    if (signal?.aborted) throw new ApiError(408, "The server did not respond within 15 seconds.");
    throw error;
  });
  if (!value || typeof value !== "object") throw new Error("The server returned no record.");
  return value as T;
}
async function list<T>(path: string) {
  const rows = await read<T[]>(path);
  if (!Array.isArray(rows)) throw new Error("The server did not return a list.");
  return rows;
}
async function record<T extends { id: string }>(path: string, id: string) {
  const value = await read<T>(`${path}/${encodeURIComponent(id)}`);
  if (value.id !== id) throw new ApiError(404, "The requested record was not found.");
  return value;
}
function query<T>(queryKey: readonly unknown[], queryFn: () => Promise<T>) {
  // Share in-flight reads across StrictMode, URL changes and sidebar consumers.
  return queryOptions({ queryKey, queryFn, staleTime: 10_000, retry: false, refetchOnWindowFocus: false });
}
export const studio = {
  projects: query(["projects"], () => list<Project>("/projects")),
  project: (id: string) => query(["project", id], () => record<ProjectDetail>("/projects", id)),
  ideas: query(["ideas"], () => list<Idea>("/ideas")),
  assets: query(["assets"], () => list<Asset>("/assets")),
  asset: (id: string) => query(["asset", id], () => record<Asset>("/assets", id)),
  script: (id: string) => query(["script", id], () => record<ScriptRecord>("/scripts", id)),
  settings: query(["settings", "status"], () => getClient().getSettings()),
  jobs: query(["jobs"], () => list<Job>("/jobs")),
  job: (id: string) => query(["job", id], () => record<Job>("/jobs", id)),
  jobEvents: (id: string, after?: number) => query(["job-events", id, after ?? 0], async () => {
    const params = after != null ? `?after=${after}` : "";
    const rows = await read<JobEvent[]>(`/jobs/${encodeURIComponent(id)}/events${params}`);
    if (!Array.isArray(rows)) throw new Error("Job events were not a list.");
    return rows;
  }),
  cancelJob: (id: string) => read<Job>(`/jobs/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  profiles: query(["voice", "profiles"], () => list<VoiceProfile>("/voice/profiles")),
  profile: (id: string) => query(["voice", "profile", id], () => record<VoiceProfile>("/voice/profiles", id)),
  samples: (id: string, emotion = "") => query(["voice", "samples", id, emotion], async () => {
    const suffix = emotion ? `?emotion=${encodeURIComponent(emotion)}` : "";
    return list<VoiceSample>(`/voice/profiles/${encodeURIComponent(id)}/samples${suffix}`);
  }),
  deleteProfile: (id: string) => read<{ status: string; id: string; deleted_samples?: string[]; dependents?: VoiceDependent[]; local_only?: boolean }>(
    `/voice/profiles/${encodeURIComponent(id)}`, { method: "DELETE" }),
  media: (q = "", kind = "") => query(["media", q, kind], async () => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (kind) params.set("kind", kind);
    const suffix = params.size ? `?${params}` : "";
    return list<MediaItem>(`/media${suffix}`);
  }),
  mediaItem: (id: string) => query(["media-item", id], () => record<MediaItem>("/media", id)),
  projectMedia: (id: string) => query(["project-media", id], () => read<ProjectMedia>(`/projects/${encodeURIComponent(id)}/media`)),
  attachMedia: (projectId: string, mediaId: string) =>
    read<{ status: string; project_id: string; media_id: string; media_ids: string[] }>(
      `/projects/${encodeURIComponent(projectId)}/media`, { method: "POST", body: JSON.stringify({ media_id: mediaId }) }),
  detachMedia: (projectId: string, mediaId: string) =>
    read<{ status: string; media_ids: string[] }>(
      `/projects/${encodeURIComponent(projectId)}/media/${encodeURIComponent(mediaId)}`, { method: "DELETE" }),
  edits: query(["edits"], () => list<EditRow>("/edits")),
  editRender: (id: string) => query(["edit-render", id], () => read<EditRender>(`/edits/${encodeURIComponent(id)}/render`)),
  capabilities: query(["capabilities"], () => read<Capabilities>("/capabilities")),
  formats: query(["formats"], () => read<{ formats: Record<string, unknown> }>("/formats")),
  healthReady: query(["health", "ready"], () => read<HealthReady>("/health/ready")),
  healthLive: query(["health", "live"], () => read<{ status: string }>("/health/live")),
  accounts: query(["accounts"], () => list<Account>("/accounts")),
  inbox: (platform = "") => query(["inbox", platform], async () => {
    const params = platform ? `?platform=${encodeURIComponent(platform)}` : "";
    return list<InboxItem>(`/inbox${params}`);
  }),
  queue: (status = "") => query(["queue", status], () =>
    list<QueueRow>(`/queue${status ? `?status=${encodeURIComponent(status)}` : ""}`)),
  analyticsOverview: query(["analytics", "overview"], () => read<Record<string, unknown>>("/analytics/overview?range=28d")),
  analyticsPosts: query(["analytics", "posts"], () => list<Record<string, unknown>>("/analytics/posts?sort=views&limit=50")),
  analyticsPost: (id: string) => query(["analytics", "post", id], () => record<Record<string, unknown> & { id: string }>("/analytics/posts", id)),
  analyticsSync: query(["analytics", "sync"], () => read<AnalyticsSync>("/analytics/sync")),
  syncAnalytics: () => read<AnalyticsSync>("/analytics/sync", { method: "POST", body: "{}" }),
  brand: query(["brand"], () => read<Record<string, unknown>>("/brand")),
  templates: query(["templates"], () => list<{ id: string; kind: string; name: string; spec: Record<string, unknown> }>("/templates")),
  knowledge: query(["kb"], () => list<KnowledgeDoc>("/kb/documents")),
  knowledgeDoc: (id: string) => query(["kb", id], () => record<KnowledgeDoc>("/kb/documents", id)),
  excludeKnowledge: (id: string, excluded: boolean, projectId?: string) =>
    read<KnowledgeDoc>(`/kb/documents/${encodeURIComponent(id)}/exclusions`, {
      method: "POST", body: JSON.stringify({ excluded, project_id: projectId ?? null }),
    }),
  calendarPost: (id: string) => query(["calendar-post", id], () => record<CalPost>("/calendar", id)),
  persona: query(["persona"], () => read<Record<string, unknown>>("/persona")),
  async assistant(message: string, conversationId: string | null) {
    const response = await fetch("/api/copilot/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ conversation_id: conversationId, message }),
    });
    if (!response.ok || !response.body) throw new ApiError(response.status, `Assistant unavailable (${response.status}).`);
    return response.body.getReader();
  },
  upcoming: query(["calendar", "upcoming"], async () => {
    const start = new Date();
    const end = new Date(start);
    end.setMonth(end.getMonth() + 1);
    const params = new URLSearchParams({ from: start.toISOString(), to: end.toISOString() });
    const result = await read<CalendarPayload>(`/calendar?${params}`);
    if (!Array.isArray(result.posts)) throw new Error("Missing calendar data.");
    return result.posts.filter(row => ["scheduled", "dry_run_scheduled"].includes(row.status) && row.scheduled_at)
      .sort((a, b) => Date.parse(a.scheduled_at ?? "") - Date.parse(b.scheduled_at ?? ""));
  }),
  history: ({ q = "", source = "", page = 1, sort = "newest", projectId = "" }: {
    q?: string; source?: string; page?: number; sort?: string; projectId?: string;
  } = {}) =>
    query(["research", q, source, page, sort, projectId], async () => {
      const params = new URLSearchParams({ q, source, page: String(page), page_size: "25", sort });
      if (projectId) params.set("project_id", projectId);
      const result = await read<ResearchPage>(`/research/runs?${params}`);
      if (!Array.isArray(result.items) || !Number.isInteger(result.total)) throw new Error("Missing research summaries.");
      return result;
    }),
  run: (id: string) => query(["run", id], async () => {
    const run = await getClient().getRun(id);
    if (run.id !== id) throw new ApiError(404, "The requested run was not found.");
    return run;
  }),
  async createProject(input: Omit<Brief, "topic"> & { title: string; idea_id?: string; formats: string[] }, key: string) {
    const result = await read<{ project_id: string; run_id: string }>("/projects", {
      method: "POST", headers: { "Idempotency-Key": key }, body: JSON.stringify({ ...input, auto_pack: true }),
    });
    if (!result.project_id || !result.run_id) throw new Error("Missing project or run ID. Retry to recover this submission.");
    return result;
  },
  moveIdea: (id: string, status: string, position: number) =>
    read<Idea>(`/ideas/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify({ status, position }) }),
  scan: () => read<{ created: string }>("/radar/scan", { method: "POST", body: "{}" }),
  async saveVersion(id: string, doc: Record<string, unknown>, expected: number) {
    const result = await read<Version>(`/assets/${encodeURIComponent(id)}/versions`, {
      method: "POST", body: JSON.stringify({ doc, expected_version: expected }),
    });
    if (result.asset_id !== id || result.version !== expected + 1 || !isRecord(result.doc)) {
      throw new ApiError(409, "Could not confirm the new revision. Compare with the saved copy.");
    }
    return result;
  },
  saveScript: (id: string, doc: Record<string, unknown>) =>
    read<ScriptRecord>(`/scripts/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(doc) }),
  assetAction: (id: string, action: "regenerate" | "approve" | "render" | "export", input: object) =>
    read<{ id?: string; job_id?: string; current_version?: number; approved?: boolean; files?: { url?: string; path?: string; kind?: string }[]; version?: number }>(`/assets/${encodeURIComponent(id)}/${action}`, {
      method: "POST", body: JSON.stringify(input),
    }),
  decideRegenerate: (id: string, decision: "accept" | "reject", input: object) =>
    read<Version & Asset>(`/assets/${encodeURIComponent(id)}/regenerate/${decision}`, {
      method: "POST", body: JSON.stringify(input),
    }),
  async waitJob(id: string) {
    for (let attempt = 0; attempt < 150; attempt++) {
      const job = await read<Job>(`/jobs/${encodeURIComponent(id)}`);
      if (job.status === "done" || job.status === "error" || job.status === "cancelled") return job;
      await new Promise(resolve => setTimeout(resolve, 400));
    }
    throw new Error("Timed out waiting for regenerate.");
  },
  audition: (id: string, text: string, emotion: string) =>
    read<{ url: string }>(`/voice/profiles/${encodeURIComponent(id)}/preview`, {
      method: "POST", body: JSON.stringify({ text, emotion }),
    }),
};
