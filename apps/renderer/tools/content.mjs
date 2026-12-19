// Content loader shared by the pipeline tools.
// JSON (*.reel.json) is the contract. Legacy *.reel.mjs modules still load.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(__dirname, "..");
export const CONTENT_DIR = path.join(ROOT, "content");
export const FIXTURES_DIR = path.join(ROOT, "fixtures");

function jsonCandidates(slug) {
  return [
    path.join(FIXTURES_DIR, `${slug}.reel.json`),
    path.join(CONTENT_DIR, `${slug}.reel.json`),
    path.join(FIXTURES_DIR, "patterns", `${slug}.reel.json`),
  ];
}

export function listSlugs() {
  const slugs = new Set();
  const add = (dir, suffix) => {
    if (!fs.existsSync(dir)) return;
    for (const f of fs.readdirSync(dir)) {
      if (f.endsWith(suffix)) slugs.add(f.slice(0, -suffix.length));
    }
  };
  add(FIXTURES_DIR, ".reel.json");
  add(CONTENT_DIR, ".reel.json");
  add(CONTENT_DIR, ".reel.mjs");
  add(path.join(FIXTURES_DIR, "patterns"), ".reel.json");
  return [...slugs];
}

/** Slug from $REEL, else first CLI arg, else the multithreading fixture. */
export function slugFromEnv() {
  return process.env.REEL || process.argv[2] || (listSlugs().includes("multithreading") ? "multithreading" : listSlugs()[0]) || null;
}

/** Local studio job dir. Audio and timeline for `npm run studio` live here. */
export function studioJobDir(slug) {
  return path.join(ROOT, "public", "studio", slug);
}

function normalizeDoc(c, slug) {
  if (!c || typeof c !== "object") throw new Error(`${slug}: content must be an object`);
  c.meta = { slug, ...(c.meta ?? {}) };
  if (!c.meta.slug) c.meta.slug = slug;
  return c;
}

export async function loadContent(slug) {
  for (const file of jsonCandidates(slug)) {
    if (!fs.existsSync(file)) continue;
    const c = JSON.parse(fs.readFileSync(file, "utf8"));
    return normalizeDoc(c, slug);
  }
  const mjs = path.join(CONTENT_DIR, `${slug}.reel.mjs`);
  if (!fs.existsSync(mjs)) throw new Error(`Content file not found for slug "${slug}" (looked for *.reel.json and ${mjs})`);
  const mod = await import(pathToFileURL(mjs).href);
  return normalizeDoc(mod.default, slug);
}

export function validateContent(c) {
  if (!c || typeof c !== "object") throw new Error("content must be an object");
  if (!Array.isArray(c.scenes) || c.scenes.length === 0) {
    throw new Error(`content "${c.meta?.slug ?? "?"}" must be { meta, scenes: [...] }`);
  }
  const ids = new Set();
  for (const s of c.scenes) {
    if (!s.id || !s.type) throw new Error(`scene missing id/type: ${JSON.stringify(s)}`);
    if (ids.has(s.id)) throw new Error(`duplicate scene id: ${s.id}`);
    ids.add(s.id);
  }
  return c;
}

export function isDirectRun(metaUrl) {
  const entry = process.argv[1];
  if (!entry) return false;
  return pathToFileURL(path.resolve(entry)).href === metaUrl;
}
