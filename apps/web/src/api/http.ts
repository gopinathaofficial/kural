import {
  extractRunId,
  normalizeEvent,
  normalizePublishResult,
  normalizeRunDetail,
  normalizeRunList,
  normalizeScript,
  normalizeSettings,
} from "./normalize";
import {
  ApiError,
  type ConnectionStatus,
  type CreateRunInput,
  type KuralClient,
  type PublishInput,
  type ReelDoc,
  type Script,
} from "./types";

async function readError(response: Response): Promise<string> {
  const text = await response.text();
  if (!text) return `HTTP ${response.status}`;
  try {
    const json = JSON.parse(text) as { detail?: unknown; message?: unknown };
    if (typeof json.detail === "string") return json.detail;
    if (json.detail && typeof json.detail === "object" && "message" in json.detail
      && typeof (json.detail as { message?: unknown }).message === "string") {
      return (json.detail as { message: string }).message;
    }
    if (typeof json.message === "string") return json.message;
  } catch {
    // keep raw text
  }
  return text;
}

export async function request(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(typeof init?.body === "string" ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (response.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event("kural:signed-out"));
  if (!response.ok) {
    throw new ApiError(response.status, await readError(response));
  }
  if (response.status === 204) return null;
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

function asScript(raw: unknown, fallbackId: string, fallbackDoc?: unknown): Script {
  const nested = raw && typeof raw === "object" && "script" in raw ? (raw as { script: unknown }).script : null;
  const script =
    normalizeScript(raw) ??
    normalizeScript(nested) ??
    normalizeScript({ id: fallbackId, reel_doc: fallbackDoc ?? raw });
  if (!script) throw new ApiError(500, "Script response was missing an id");
  return script;
}

export function createHttpClient(): KuralClient {
  return {
    youtubeStartUrl: "/api/auth/youtube/start",

    async listRuns() {
      return normalizeRunList(await request("/runs"));
    },

    async createRun(input: CreateRunInput) {
      const raw = await request("/runs", { method: "POST", body: JSON.stringify(input) });
      const runId = extractRunId(raw);
      if (!runId) throw new ApiError(500, "Create run response did not include run_id");
      return { runId };
    },

    async getRun(id: string) {
      return normalizeRunDetail(await request(`/runs/${encodeURIComponent(id)}`));
    },

    subscribeEvents(runId, onEvent, onConnection) {
      let stopped = false;
      let source: EventSource | null = null;
      let timer: number | null = null;
      let attempt = 0;

      const emit = (event: MessageEvent<string>, fallbackType: string) => {
        if (!event.data) return;
        try {
          onEvent(normalizeEvent(JSON.parse(event.data) as unknown, fallbackType));
        } catch {
          onEvent(normalizeEvent({ message: event.data, type: fallbackType }, fallbackType));
        }
      };

      const connect = () => {
        if (stopped) return;
        onConnection(attempt === 0 ? "connecting" : "reconnecting");
        source = new EventSource(`/api/runs/${encodeURIComponent(runId)}/events`);
        source.onopen = () => {
          attempt = 0;
          onConnection("open");
        };
        source.onmessage = (event) => emit(event, "message");
        for (const name of ["node", "log", "progress", "status", "node_start", "node_end"]) {
          source.addEventListener(name, (event) => emit(event as MessageEvent<string>, name));
        }
        source.onerror = () => {
          if (stopped) return;
          onConnection("reconnecting");
          source?.close();
          attempt += 1;
          const delay = Math.min(1000 * 2 ** Math.min(attempt, 3), 8000);
          timer = window.setTimeout(connect, delay);
        };
      };

      connect();
      return () => {
        stopped = true;
        source?.close();
        if (timer !== null) window.clearTimeout(timer);
        onConnection("closed" satisfies ConnectionStatus);
      };
    },

    async saveScript(scriptId: string, doc: ReelDoc) {
      const raw = await request(`/scripts/${encodeURIComponent(scriptId)}`, {
        method: "PUT",
        body: JSON.stringify(doc),
      });
      return asScript(raw ?? { id: scriptId, reel_doc: doc }, scriptId, doc);
    },

    async regenerateScene(scriptId: string, sceneId: string, instruction: string) {
      const raw = await request(
        `/scripts/${encodeURIComponent(scriptId)}/scenes/${encodeURIComponent(sceneId)}/regenerate`,
        { method: "POST", body: JSON.stringify({ instruction }) },
      );
      return asScript(raw, scriptId);
    },

    async resume(runId: string, action: string, payload?: unknown) {
      await request(`/runs/${encodeURIComponent(runId)}/resume`, {
        method: "POST",
        body: JSON.stringify(payload === undefined ? { action } : { action, payload }),
      });
    },

    async renderScript(scriptId: string) {
      await request(`/scripts/${encodeURIComponent(scriptId)}/render`, { method: "POST" });
    },

    async publish(renderId: string, input: PublishInput) {
      return normalizePublishResult(
        await request(`/renders/${encodeURIComponent(renderId)}/publish`, {
          method: "POST",
          body: JSON.stringify(input),
        }),
      );
    },

    async getSettings() {
      return normalizeSettings(await request("/settings/status"));
    },

    async saveSettings(input) {
      await request("/settings", { method: "PATCH", body: JSON.stringify(input) });
    },

    async saveInstagramToken(token: string) {
      await request("/auth/instagram/token", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
    },
  };
}
