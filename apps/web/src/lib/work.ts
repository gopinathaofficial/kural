import { asString, isRecord } from "../api/normalize";
import type { Asset } from "../api/studio";

export function revision(asset: Asset) {
  return asset.versions?.find(row => row.version === asset.current_version && row.asset_id === asset.id);
}

function sceneText(item: Record<string, unknown>) {
  return asString(item.headline) ?? asString(item.narration) ?? asString(item.text)
    ?? asString(item.title) ?? asString(item.term) ?? asString(item.definition);
}

export function excerpt(asset: Asset) {
  const doc = asset.doc;
  const reel = isRecord(doc.reel) ? doc.reel : doc;
  const scenes = [reel.scenes, doc.slides, doc.posts, doc.script].find(Array.isArray);
  const last = Array.isArray(scenes) ? scenes[scenes.length - 1] : undefined;
  const first = Array.isArray(scenes) ? scenes[0] : undefined;
  const item = isRecord(last) ? last : isRecord(first) ? first : isRecord(doc.slide) ? doc.slide : doc;
  return sceneText(item) ?? asString(doc.markdown) ?? asString(doc.caption) ?? asset.title;
}

export function lastSceneLabel(asset: Asset) {
  const doc = asset.doc;
  const reel = isRecord(doc.reel) ? doc.reel : doc;
  const scenes = Array.isArray(reel.scenes) ? reel.scenes : Array.isArray(doc.slides) ? doc.slides : [];
  const last = scenes[scenes.length - 1];
  if (!isRecord(last)) return null;
  const name = asString(last.id) ?? asString(last.title) ?? asString(last.headline);
  return name ? name.replaceAll("_", " ") : null;
}

export function syntheticResearchText(value: string | null | undefined) {
  const text = value?.trim() ?? "";
  return /^Result of [^:]+:/.test(text) || /^Finding \d+ from /.test(text);
}

export function regenerateScopes(asset: { kind: string; doc?: Record<string, unknown> }) {
  const doc = asset.doc ?? {};
  const reel = doc.reel && typeof doc.reel === "object" ? doc.reel as Record<string, unknown> : doc;
  const list = (value: unknown) => Array.isArray(value) ? value : [];
  if (asset.kind === "reel") {
    return list(reel.scenes).map((_, index) => ({
      part: index,
      label: index === 0 ? "Hook" : `Scene ${index + 1}`,
    }));
  }
  if (asset.kind === "carousel" || asset.kind === "linkedin_doc") {
    return list(doc.slides).map((_, index) => ({
      part: index,
      label: index === 0 ? "Hook" : `Slide ${index + 1}`,
    }));
  }
  if (asset.kind === "image_post") return [{ part: 0, label: "Hook" }];
  if (asset.kind === "thread") {
    return list(doc.posts).map((_, index) => ({
      part: index,
      label: index === 0 ? "Hook" : `Post ${index + 1}`,
    }));
  }
  if (asset.kind === "linkedin" || asset.kind === "blog") {
    return [{ part: 0, label: "Hook" }, { part: 1, label: "Body" }];
  }
  if (asset.kind === "yt_long") {
    return [{ part: 0, label: "Hook" }, ...list(doc.script).map((_, index) => ({
      part: index + 1, label: `Section ${index + 1}`,
    }))];
  }
  if (asset.kind === "thumbnail") {
    return list(doc.variants).map((_, index) => ({ part: index, label: `Hook ${index + 1}` }));
  }
  return [{ part: 0, label: "Hook" }];
}

export function kindLabel(value: string) {
  const labels: Record<string, string> = { reel: "Reel", carousel: "Carousel", image_post: "Image post", thread: "X thread",
    linkedin: "LinkedIn", linkedin_doc: "LinkedIn document", yt_long: "YouTube script", blog: "Blog", thumbnail: "Thumbnail" };
  return labels[value] ?? value.replaceAll("_", " ");
}

export function needsReview(asset: Asset) {
  return ["draft", "needs_review", "in_review", "pending_review", "generated"].includes(asset.status);
}

export function dateLabel(value: string | null | undefined) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  return date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export function upcomingLabel(value: string | null | undefined, timeZone = "Asia/Kolkata") {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  const day = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" });
  const today = day.format(new Date());
  const when = day.format(date);
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", timeZone });
  const zone = timeZone === "Asia/Kolkata" ? "IST" : timeZone;
  if (when === today) return `Today · ${time} ${zone}`;
  return `${date.toLocaleDateString(undefined, { month: "short", day: "numeric", timeZone })} · ${time} ${zone}`;
}
