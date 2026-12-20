export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export type Audience = "beginner" | "intermediate" | "senior";

export type CreateRunInput = {
  topic: string;
  audience: Audience;
  angle: string;
  target_seconds: number;
  auto_approve: boolean;
};

export type RunSummary = {
  id: string;
  topic: string;
  status: string;
  costUsd: number | null;
  createdAt: string | null;
  thumbUrl: string | null;
};

export type Source = {
  id: string;
  publishedAt?: string | null;
  retrievedAt?: string | null;
  url: string;
  title: string;
  domain: string;
  score: number | null;
  scoreRationale?: string | null;
  excerpt: string | null;
  sourceType?: string | null;
  engagement?: Record<string, number> | null;
};

export type Fact = {
  id: string;
  claim: string;
  support: string;
  sourceIds: string[];
};

export type ResearchReport = {
  summary: string | null;
  facts: Fact[];
  misconceptions: string[];
  analogies: string[];
  openGaps: string[];
};

export type Scene = {
  id: string;
  type: string;
  narration: string;
  caption: string | null;
  props: Record<string, unknown>;
};

export type CriticScore = {
  name: string;
  score: number;
};

export type YoutubeCaptions = {
  title: string;
  description: string;
};

export type InstagramCaptions = {
  caption: string;
  hashtags: string[];
};

export type PlatformCaptions = {
  youtube: YoutubeCaptions;
  instagram: InstagramCaptions;
};

export type Script = {
  id: string;
  version: number | null;
  meta: Record<string, unknown>;
  scenes: Scene[];
  criticScores: CriticScore[];
  criticAverage: number | null;
  criticNotes: string[];
  captions: PlatformCaptions;
  approved: boolean;
};

export type QaCheck = {
  name: string;
  passed: boolean | null;
  detail: string | null;
};

export type QaReport = {
  passed: boolean | null;
  checks: QaCheck[];
};

export type Render = {
  id: string;
  scriptId: string | null;
  status: string;
  progress: number | null;
  mp4Url: string | null;
  thumbUrl: string | null;
  qa: QaReport | null;
};

export type Post = {
  id: string;
  platform: string;
  status: string;
  url: string | null;
  scheduledAt: string | null;
  error: string | null;
};

export type RunDetail = RunSummary & {
  projectId?: string | null;
  error?: string | null;
  scripts?: Script[];
  renders?: Render[];
  brief: {
    topic: string | null;
    audience: string | null;
    angle: string | null;
    targetSeconds: number | null;
    autoApprove: boolean | null;
  };
  report: ResearchReport | null;
  sources: Source[];
  script: Script | null;
  render: Render | null;
  posts: Post[];
};

export type RunEvent = {
  id: string;
  ts: string;
  type: string;
  node: string | null;
  message: string | null;
  progress: number | null;
  status: string | null;
};

export type SettingsStatus = {
  deepseek: boolean | null;
  searxng: boolean | null;
  renderer: boolean | null;
  youtube: boolean | null;
  instagram: boolean | null;
  brand: string | null;
  handle: string | null;
  voice: string | null;
};

export type PublishInput = {
  platforms: string[];
  scheduled_at: string | null;
  captions: PlatformCaptions;
};

export type PublishResult = {
  dryRun: boolean;
  posts: Post[];
  message: string;
};

export type ConnectionStatus = "connecting" | "open" | "reconnecting" | "closed";

export type ReelDoc = {
  meta: Record<string, unknown>;
  scenes: Record<string, unknown>[];
};

export interface KuralClient {
  listRuns(): Promise<RunSummary[]>;
  createRun(input: CreateRunInput): Promise<{ runId: string }>;
  getRun(id: string): Promise<RunDetail>;
  subscribeEvents(
    runId: string,
    onEvent: (event: RunEvent) => void,
    onConnection: (status: ConnectionStatus) => void,
  ): () => void;
  saveScript(scriptId: string, doc: ReelDoc): Promise<Script>;
  regenerateScene(scriptId: string, sceneId: string, instruction: string): Promise<Script>;
  resume(runId: string, action: string, payload?: unknown): Promise<void>;
  renderScript(scriptId: string): Promise<void>;
  publish(renderId: string, input: PublishInput): Promise<PublishResult>;
  getSettings(): Promise<SettingsStatus>;
  saveSettings(input: { brand: string; handle: string; voice: string }): Promise<void>;
  saveInstagramToken(token: string): Promise<void>;
  youtubeStartUrl: string;
}
