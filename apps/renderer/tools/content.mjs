// Content loader shared by the pipeline tools.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(__dirname, "..");
export const CONTENT_DIR = path.join(ROOT, "content");

export function listSlugs() {
  if (!fs.existsSync(CONTENT_DIR)) return [];
  return fs
    .readdirSync(CONTENT_DIR)
    .filter((f) => f.endsWith(".reel.mjs"))
    .map((f) => f.replace(/\.reel\.mjs$/, ""));
}

/** Slug from $REEL, else first CLI arg, else the first content file found. */
export function slugFromEnv() {
  return process.env.REEL || process.argv[2] || listSlugs()[0] || null;
}

export async function loadContent(slug) {
  const file = path.join(CONTENT_DIR, `${slug}.reel.mjs`);
  if (!fs.existsSync(file)) throw new Error(`Content file not found: ${file}`);
  const mod = await import(pathToFileURL(file).href);
  const c = mod.default;
  if (!c || typeof c !== "object") throw new Error(`${slug}: content must default-export an object`);
  c.meta = { slug, ...(c.meta ?? {}) };
  return c;
}

export function validateContent(c) {
  if (!Array.isArray(c.scenes) || c.scenes.length === 0) {
    throw new Error(`content "${c.meta.slug}" must export { meta, scenes: [...] }`);
  }
  for (const s of c.scenes) {
    if (!s.id || !s.type) throw new Error(`scene missing id/type: ${JSON.stringify(s)}`);
  }
  return c;
}
