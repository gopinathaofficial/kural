declare module "../tools/tts.mjs" {
  export function tts(doc: unknown, jobDir: string): Promise<void>;
}

declare module "../tools/build-timeline.mjs" {
  export function buildTimeline(
    doc: unknown,
    jobDir: string,
    options?: { audioBaseUrl?: string; audioPathPrefix?: string; wordTimings?: unknown },
  ): unknown;
}

declare module "../tools/music.mjs" {
  export function music(timeline: unknown, jobDir: string, options?: { mood?: string }): Promise<string>;
}
