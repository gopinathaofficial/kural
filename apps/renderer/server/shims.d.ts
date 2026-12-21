declare module "../tools/tts.mjs" {
  export function tts(doc: unknown, jobDir: string): Promise<void>;
}

declare module "../tools/prebuilt-audio.mjs" {
  export function verifyPrebuiltAudio(doc: unknown, jobDir: string): unknown;
}

declare module "../tools/build-timeline.mjs" {
  export function buildTimeline(
    doc: unknown,
    jobDir: string,
    options?: { audioBaseUrl?: string; assetBaseUrl?: string; audioPathPrefix?: string; wordTimings?: unknown },
  ): unknown;
}

declare module "../tools/music.mjs" {
  export function music(timeline: unknown, jobDir: string, options?: { mood?: string }): Promise<string>;
}

declare module "../tools/sfx.mjs" {
  export function sfx(timeline: unknown, jobDir: string): Promise<{ path: string; events: number }>;
  export function planSfx(timeline: unknown): Array<{ kind: string; t: number }>;
}

declare module "pdf-lib" {
  export class PDFDocument {
    static create(): Promise<PDFDocument>;
    static load(bytes: Uint8Array | ArrayBuffer): Promise<PDFDocument>;
    embedPng(bytes: Uint8Array | ArrayBuffer): Promise<{ width: number; height: number }>;
    addPage(size: [number, number]): { drawImage: (image: unknown, opts: unknown) => void };
    save(): Promise<Uint8Array>;
    getPageCount(): number;
  }
}
