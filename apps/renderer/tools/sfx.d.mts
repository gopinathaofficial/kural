export function sfx(timeline: unknown, jobDir: string): Promise<{ path: string; events: number }>;
export function planSfx(timeline: unknown): Array<{ kind: string; t: number }>;
export function hasSfx(timeline: unknown): boolean;
