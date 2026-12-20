import type { Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { A, B, expect, expectLostResponse, project, quoteA, quoteB, test } from "./studio";

const reportA = "/projects/project-a/research/run-a";
const reportB = "/projects/project-b/research/run-b";

function gate() {
  let resolve!: () => void;
  const promise = new Promise<void>(open => { resolve = open; });
  return { resolve, promise };
}

async function shell(page: Page) {
  await expect(page.getByRole("main")).toHaveCount(1);
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.getByRole("navigation", { name: "Primary" })).toHaveCount(1);
  await expect(page.getByRole("banner", { name: "Studio toolbar" })).toHaveCount(1);
}

async function report(page: Page, suffix: "a" | "b") {
  const a = suffix === "a";
  const url = a ? reportA : reportB;
  await expect(page).toHaveURL((location) => location.pathname === url);
  await expect(page.locator("[data-run-id]")).toHaveAttribute("data-run-id", `run-${suffix}`);
  await expect(page.locator(".run-switch code")).toHaveText(`run-${suffix}`);
  await expect(page.locator("h1")).toHaveText(a ? A : B);
  await expect(page.getByRole("main")).toContainText(a ? quoteA : quoteB);
  await expect(page.locator(`a[aria-current][href="${url}"]`)).toBeVisible();
  await expect(page.locator(`a[href="/projects/project-${suffix}/drafts"]`).first()).toBeVisible();
  await expect(page.locator(`a[href="/projects/project-${a ? "b" : "a"}/drafts"]`)).toHaveCount(0);
  await expect(page.getByText(a ? quoteA : quoteB, { exact: true }).first()).toBeVisible();
  await expect(page.getByText(a ? quoteB : quoteA, { exact: true })).toHaveCount(0);
  await shell(page);
}

test("NAV-01 · late A cannot replace B; history, legacy and shortcuts retain identity", async ({ studio: page, baseURL }) => {
  const writes: string[] = [];
  page.on("request", req => {
    if (req.method() !== "GET") writes.push(`${req.method()} ${req.url()}`);
  });
  await page.goto("/");
  await expect(page.getByRole("main")).toContainText("Redis");
  await shell(page);
  const first = page.locator(`a[href="${reportA}"]`).first();
  const second = page.locator(`a[href="${reportB}"]`).first();
  await expect(first).toBeVisible();
  await expect(second).toBeVisible();

  // Delay a real API response, without replacing its contents or reloading the SPA.
  const held = gate();
  const release = gate();
  const finished = gate();
  await page.route(`${baseURL}/api/runs/run-a`, async route => {
    const response = await route.fetch({ maxRedirects: 0 });
    expect(response.ok()).toBe(true);
    held.resolve();
    await release.promise;
    await route.fulfill({ response });
    finished.resolve();
  }, { times: 1 });
  try {
    await first.click();
    await held.promise;
    await page.keyboard.press("Control+k");
    await page.getByRole("dialog").getByRole("option", { name: "Research history" }).click();
    await expect(page).toHaveURL("/research");
    await second.click();
    await report(page, "b");
  } finally {
    release.resolve();
  }
  await finished.promise;
  await report(page, "b");
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("dialog")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.goBack();
  await expect(first).toBeVisible();
  await page.goBack();
  await report(page, "a");
  await page.goForward();
  await expect(second).toBeVisible();
  await page.goForward();
  await report(page, "b");
  await page.reload();
  await report(page, "b");
  await page.getByRole("button", { name: "Evidence 1" }).click();
  await expect(page).toHaveURL(/claim=claim-1&source=ref-1/);
  await expect(page.locator("blockquote")).toHaveText(quoteB);
  await page.reload();
  await expect(page.locator("blockquote")).toHaveText(quoteB);
  await page.goto(`${reportB}?claim=claim-1&source=ref-0`);
  await expect(page.getByRole("heading", { name: "Needs check" })).toBeVisible();
  await expect(page.locator("blockquote")).toHaveCount(0);
  await page.goto("/runs/run-a?tab=research");
  await report(page, "a");
  await page.goto("/runs/run-a-old?tab=research");
  await expect(page).toHaveURL(/\/projects\/project-a\/research\/run-a-old/);
  await expect(page.getByText("The previous test used allkeys-lru.", { exact: true }).first()).toBeVisible();
  await page.goto("/runs/legacy?tab=research");
  await expect(page.locator("h1")).toHaveText("Legacy queue retries");
  await expect(page.getByText("The retry token is durable.", { exact: true }).first()).toBeVisible();
  await shell(page);
  expect(writes).toEqual([]);
});

test("NAV-01 · filter before pagination finds the sole GitHub source at row 27", async ({ studio: page }) => {
  const summaries: string[] = [];
  const details: string[] = [];
  page.on("request", req => {
    const url = new URL(req.url());
    if (url.pathname === "/api/research/runs") summaries.push(url.searchParams.get("source") ?? "");
    if (url.pathname.startsWith("/api/runs/")) details.push(url.pathname);
  });
  await page.goto("/research");
  await expect(page.getByText("1–25 of 27")).toBeVisible();
  await expect(page.getByText("GitHub page two")).toHaveCount(0);
  await page.getByRole("combobox", { name: /source/i }).selectOption("github");
  const match = page.locator('a[href="/runs/last-match?tab=research"]').first();
  await expect(match).toBeVisible();
  await expect(page).toHaveURL(/source=github/);
  expect(summaries).toEqual(["", "github"]);
  expect(details).toEqual([]);
  await match.click();
  await expect(page.getByRole("main")).toContainText("The repository uses a lock.");
  await expect(page.getByText("The repository uses a lock.", { exact: true }).first()).toBeVisible();
  await page.goBack();
  await expect(match).toBeVisible();
  await expect(page.getByRole("combobox", { name: /source/i })).toHaveValue("github");
});

// This query is intentionally independent of list filtering and pagination in the UI.
function persisted(idea: "idea-0" | "idea-1") {
  if (!/^kural_studio_[a-f0-9]{20}$/.test(project)) throw Error("Scratch only");
  return JSON.parse(execFileSync(process.env.KURAL_DOCKER!, [
    "exec", `${project}-postgres-1`, "psql", "-U", "kural", "-d", "kural", "-XAtq",
    "-v", "ON_ERROR_STOP=1", "-c", `BEGIN READ ONLY;
      WITH p AS (SELECT id FROM projects WHERE idea_id='${idea}'),
        r AS (SELECT * FROM runs WHERE project_id IN (SELECT id FROM p))
      SELECT json_build_object(
        'projects', (SELECT json_agg(id) FROM p),
        'runs', (SELECT json_agg(id) FROM r),
        'autoApprove', (SELECT count(*) FROM r WHERE auto_approve),
        'reports', (SELECT count(*) FROM reports WHERE run_id IN (SELECT id FROM r)),
        'research', (SELECT json_agg(status) FROM jobs WHERE kind='run.research'
                       AND payload->>'run_id' IN (SELECT id FROM r)),
        'packs', (SELECT json_agg(status) FROM jobs WHERE kind='pack.generate'
                       AND payload->>'run_id' IN (SELECT id FROM r)),
        'drafts', (SELECT json_agg(kind ORDER BY kind) FROM assets WHERE project_id IN (SELECT id FROM p)),
        'versions', (SELECT count(*) FROM asset_versions v JOIN assets a ON a.id=v.asset_id
                      WHERE a.project_id IN (SELECT id FROM p) AND a.current_version=v.version AND v.doc <> '{}'::jsonb),
        'scripts', (SELECT count(*) FROM scripts WHERE run_id IN (SELECT id FROM r)),
        'renders', (SELECT count(*) FROM renders),
        'deliveries', (SELECT count(*) FROM posts),
        'unsafeJobs', (SELECT count(*) FROM jobs WHERE kind ~ 'render|publish|schedule'));
      COMMIT;`,
  ], { encoding: "utf8" }));
}

for (const { idea, title, formats } of [
  { idea: "idea-0", title: "Deduplicate queue retries", formats: ["reel", "carousel"] },
  { idea: "idea-1", title: "Compare cache policies", formats: ["blog"] },
] as const) {
  test(`IDEA-02 · lost response and concurrent retries: ${formats.join(" + ")}`, async ({ studio: page, baseURL }) => {
    await page.goto("/ideas");
    const row = page.getByRole("link", { name: title });
    const panel = page.getByRole("complementary", { name: "Idea" });
    await row.click();
    await expect(panel.getByRole("heading", { name: title })).toBeVisible();
    await panel.getByRole("button", { name: "Close" }).click();
    await row.click();
    await page.reload();
    await panel.getByRole("link", { name: "Create project" }).click();
    await expect(page.getByLabel("Title", { exact: true })).toHaveValue(title);
    const next = page.getByRole("button", { name: "Continue" });
    await next.click();
    await expect(page.locator('[id^="format-"][aria-pressed=true]')).toHaveCount(0);
    for (const format of formats) await page.locator(`#format-${format}`).click();
    await next.click();
    expect(persisted(idea).projects).toBeNull();

    const keys: string[] = [];
    const results: { project_id: string; run_id: string }[] = [];
    await page.route(`${baseURL}/api/projects`, async route => {
      const request = route.request();
      if (request.method() !== "POST") return route.fallback();
      keys.push(request.headers()["idempotency-key"]);
      expect(request.postDataJSON()).toMatchObject({ idea_id: idea, formats });
      if (keys.length === 1) {
        const response = await route.fetch({ maxRedirects: 0 });
        expect(response.ok()).toBe(true);
        results.push(await response.json());
        expectLostResponse(page);
        return route.abort("failed"); // The server committed; the browser did not receive it.
      }
      const retries = await Promise.all([route.fetch({ maxRedirects: 0 }), route.fetch({ maxRedirects: 0 })]);
      for (const retry of retries) {
        expect(retry.ok()).toBe(true);
        results.push(await retry.json());
      }
      await route.fulfill({ response: retries[0] });
    });
    await page.getByRole("button", { name: /^Research and draft/ }).click();
    await page.getByRole("button", { name: "Retry", exact: true }).click();
    await expect(page).toHaveURL(/\/projects\/[^/]+\/research\//);
    expect(keys[0]).toBeTruthy();
    expect(keys).toEqual([keys[0], keys[0]]);
    expect(results).toEqual([results[0], results[0], results[0]]);
    const { project_id: id, run_id: run } = results[0];
    await expect(page).toHaveURL(`/projects/${id}/research/${run}`);
    await expect.poll(() => persisted(idea), { timeout: 45_000, intervals: [500, 1000, 2000] }).toEqual({
      projects: [id], runs: [run], autoApprove: 0, research: ["done"], reports: 1, packs: ["done"],
      drafts: [...formats].sort(), versions: formats.length,
      scripts: 0, renders: 0, deliveries: 0, unsafeJobs: 0,
    });
    await page.goto(`/ideas?idea=${idea}`);
    await expect(panel.getByRole("link", { name: "Open project" })).toHaveAttribute("href", `/projects/${id}`);
    await expect(panel.getByRole("link", { name: "Create project" })).toHaveCount(0);
    expect(keys).toHaveLength(2);
  });
}

function scratchExec(args: string[]) {
  if (!/^kural_studio_[a-f0-9]{20}$/.test(project)) throw Error("Scratch only");
  return execFileSync(process.env.KURAL_DOCKER!, args, { encoding: "utf8" });
}

function reelState() {
  return JSON.parse(scratchExec([
    "exec", `${project}-postgres-1`, "psql", "-U", "kural", "-d", "kural", "-XAtq",
    "-v", "ON_ERROR_STOP=1", "-c", `BEGIN READ ONLY;
      SELECT json_build_object(
        'status', (SELECT status FROM assets WHERE id='reel-a'),
        'approved', (SELECT approved FROM asset_versions WHERE id='reel-a-2'),
        'version', (SELECT current_version FROM assets WHERE id='reel-a'),
        'job', (SELECT json_build_object('id', id, 'status', status, 'error', error)
                  FROM jobs WHERE kind='asset.render' AND payload->>'asset_id'='reel-a'
                  ORDER BY created_at DESC LIMIT 1),
        'posts', (SELECT count(*) FROM posts),
        'livePosts', (SELECT count(*) FROM posts WHERE status IN ('published', 'scheduled')));
      COMMIT;`,
  ]));
}

test("RENDER-09 · approve and render seed reel, then Calendar lists it dry-run only", async ({ studio: page, baseURL }) => {
  test.setTimeout(600_000);
  await page.route(`${baseURL}/api/assets/reel-a/approve`, route => route.continue());
  await page.route(`${baseURL}/api/assets/reel-a/render`, route => route.continue());

  const ready = await page.request.get("/api/health/ready", { maxRedirects: 0 });
  expect(await ready.json()).toMatchObject({ publish_dry_run: true });
  const before = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  expect(await before.json()).toMatchObject({
    id: "reel-a", kind: "reel", current_version: 2, status: "draft",
    doc: { reel: { meta: { hashtags: ["#redis", "#databases"] }, scenes: [
      { id: "hook" }, { id: "explanation" }, { id: "mechanism" }, { id: "points" }, { id: "close" },
    ] } },
  });

  await page.goto("/projects/project-a/assets/reel-a/edit");
  await expect(page.locator("h1")).toContainText(A);
  await expect(page.locator(".scene-row")).toHaveCount(5);
  await page.getByRole("button", { name: "Review v2" }).click();
  const review = page.getByRole("dialog", { name: "Review reel · v2" });
  await expect(review).toBeVisible();
  await expect(review).toContainText("Nothing will be posted.");
  await expect(review.getByRole("button", { name: "Approve and render v2" })).toBeVisible();
  await review.getByRole("button", { name: "Approve and render v2" }).click();
  await expect(review.getByRole("status")).toContainText("Approved and queued render");
  await expect(review.getByRole("status")).toContainText("Nothing was posted.");

  await expect.poll(() => reelState(), { timeout: 540_000, intervals: [2000, 4000, 8000] }).toMatchObject({
    status: "rendered", approved: true, version: 2, posts: 0, livePosts: 0,
    job: { status: "done" },
  });

  const rendered = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const body = await rendered.json() as { status: string; files?: { kind?: string; path?: string }[] };
  expect(body.status).toBe("rendered");
  expect(body.files?.some(file => file.kind === "mp4" || String(file.path ?? "").endsWith(".mp4"))).toBe(true);

  await page.goto("/calendar");
  await expect(page.locator("h1")).toHaveText("Calendar");
  await expect(page.getByText("Mode: Dry run · Nothing goes live.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ready to schedule" })).toBeVisible();
  const listed = page.getByRole("button", { name: /Why Redis evicts keys/ });
  await expect(listed).toBeVisible();
  await expect(listed).toContainText("Reel");
  await expect(page.getByRole("button", { name: /Why Redis expires keys/ })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Live history" })).toBeVisible();
  await expect(page.getByText("No live deliveries in this range.")).toBeVisible();
  await shell(page);
});

function deliveryState() {
  return JSON.parse(scratchExec([
    "exec", `${project}-postgres-1`, "psql", "-U", "kural", "-d", "kural", "-XAtq",
    "-v", "ON_ERROR_STOP=1", "-c", `BEGIN READ ONLY;
      SELECT json_build_object(
        'assetVersion', (SELECT current_version FROM assets WHERE id='reel-a'),
        'assetStatus', (SELECT status FROM assets WHERE id='reel-a'),
        'approved', (SELECT approved FROM asset_versions WHERE asset_id='reel-a'
                      AND version=(SELECT current_version FROM assets WHERE id='reel-a')),
        'v2Narration', (SELECT doc->'reel'->'scenes'->1->>'narration' FROM asset_versions
                         WHERE id='reel-a-2'),
        'currentNarration', (SELECT v.doc->'reel'->'scenes'->1->>'narration'
                               FROM asset_versions v JOIN assets a ON a.id=v.asset_id
                              WHERE a.id='reel-a' AND v.version=a.current_version),
        'posts', (SELECT count(*) FROM posts),
        'livePosts', (SELECT count(*) FROM posts WHERE mode='live' OR status IN ('published', 'scheduled')),
        'delivery', (SELECT json_build_object(
            'id', id, 'status', status, 'mode', mode, 'platform', platform, 'format', format,
            'asset_version', asset_version,
            'snapshotVersion', snapshot->>'version',
            'snapshotMode', snapshot->>'mode',
            'snapshotNarration', snapshot->'doc'->'reel'->'scenes'->1->>'narration',
            'files', snapshot->'files')
          FROM posts WHERE asset_id='reel-a' ORDER BY scheduled_at DESC LIMIT 1));
      COMMIT;`,
  ]));
}

async function ensureRenderedReel(page: Page, baseURL: string | undefined) {
  await page.route(`${baseURL}/api/assets/reel-a/approve`, route => route.continue());
  await page.route(`${baseURL}/api/assets/reel-a/render`, route => route.continue());
  const current = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const body = await current.json() as { status: string; files?: { kind?: string; path?: string }[] };
  const rendered = ["rendered", "scheduled"].includes(body.status)
    && body.files?.some(file => file.kind === "mp4" || String(file.path ?? "").endsWith(".mp4"));
  if (rendered) return;
  await page.goto("/projects/project-a/assets/reel-a/edit");
  await expect(page.getByRole("button", { name: /Review v\d+/ })).toBeVisible();
  await page.getByRole("button", { name: /Review v\d+/ }).click();
  const review = page.getByRole("dialog", { name: /Review reel · v\d+/ });
  await expect(review).toBeVisible();
  await review.getByRole("button", { name: /Approve and render v\d+/ }).click();
  await expect(review.getByRole("status")).toContainText("Nothing was posted.");
  await expect.poll(() => reelState(), { timeout: 540_000, intervals: [2000, 4000, 8000] }).toMatchObject({
    status: "rendered", approved: true, posts: 0, livePosts: 0, job: { status: "done" },
  });
}

test("POST-07 · dry-run schedule of the rendered reel stays frozen after a newer revision", async ({ studio: page, baseURL }) => {
  test.setTimeout(600_000);
  await page.route(`${baseURL}/api/calendar`, route => route.continue());
  await page.route(`${baseURL}/api/assets/reel-a/versions`, route => route.continue());

  const ready = await page.request.get("/api/health/ready", { maxRedirects: 0 });
  expect(await ready.json()).toMatchObject({ publish_dry_run: true });
  await ensureRenderedReel(page, baseURL);

  const before = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const rendered = await before.json() as {
    current_version: number; status: string; approved: boolean;
    files?: { kind?: string; path?: string; sha256?: string }[];
    doc: { reel: { scenes: { id: string; narration?: string }[] } };
  };
  expect(rendered.status).toBe("rendered");
  expect(rendered.approved).toBe(true);
  expect(rendered.current_version).toBe(2);
  const frozenNarration = rendered.doc.reel.scenes[1]?.narration;
  expect(frozenNarration).toBeTruthy();
  const frozenFiles = rendered.files ?? [];
  expect(frozenFiles.some(file => file.kind === "mp4" || String(file.path ?? "").endsWith(".mp4"))).toBe(true);

  await page.goto("/calendar");
  await expect(page.getByText("Mode: Dry run · Nothing goes live.")).toBeVisible();
  await page.getByRole("button", { name: /Why Redis evicts keys/ }).click();
  const panel = page.getByRole("dialog", { name: "Review delivery" });
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("Dry run · Nothing goes live");
  await panel.getByLabel("Date and time").fill("2026-12-27T19:00");
  await panel.getByRole("button", { name: "Schedule dry run" }).click();
  await expect(panel).toHaveCount(0);

  await expect.poll(() => deliveryState(), { timeout: 15_000 }).toMatchObject({
    assetVersion: 2, posts: 1, livePosts: 0,
    delivery: { status: "dry_run_scheduled", mode: "dry_run", asset_version: 2, snapshotVersion: "2" },
  });
  const scheduled = deliveryState();
  const deliveryId = scheduled.delivery.id as string;
  const frozen = await page.request.get(`/api/calendar/${deliveryId}`, { maxRedirects: 0 });
  const frozenBody = await frozen.json() as {
    status: string; mode: string; asset_version: number;
    snapshot: { version: number; mode: string; files: { path?: string; sha256?: string }[]; doc: { reel: { scenes: { narration?: string }[] } } };
  };
  expect(frozenBody).toMatchObject({ status: "dry_run_scheduled", mode: "dry_run", asset_version: 2 });
  expect(frozenBody.snapshot.version).toBe(2);
  expect(frozenBody.snapshot.mode).toBe("dry_run");
  expect(frozenBody.snapshot.doc.reel.scenes[1]?.narration).toBe(frozenNarration);
  expect(frozenBody.snapshot.files.map(file => file.sha256).filter(Boolean)).toEqual(
    frozenFiles.map(file => file.sha256).filter(Boolean),
  );

  await page.goto("/projects/project-a/assets/reel-a/edit");
  await page.locator(".scene-row").filter({ hasText: /explanation/i }).click();
  const newer = "Frozen delivery must keep revision two.";
  await page.getByLabel("Narration").fill(newer);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.locator(".edit-controls").getByRole("status")).toHaveText("Saved v3");

  const edited = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const editedBody = await edited.json() as {
    current_version: number; status: string; approved: boolean;
    doc: { reel: { scenes: { id: string; narration?: string }[] } };
  };
  expect(editedBody).toMatchObject({ current_version: 3, status: "draft", approved: false });
  expect(editedBody.doc.reel.scenes[1]).toMatchObject({ id: "explanation", narration: newer });

  const stillFrozen = await page.request.get(`/api/calendar/${deliveryId}`, { maxRedirects: 0 });
  const stillBody = await stillFrozen.json() as typeof frozenBody;
  expect(stillBody.asset_version).toBe(2);
  expect(stillBody.snapshot.version).toBe(2);
  expect(stillBody.snapshot.doc.reel.scenes[1]?.narration).toBe(frozenNarration);
  expect(stillBody.snapshot.files).toEqual(frozenBody.snapshot.files);
  expect(stillBody.mode).toBe("dry_run");
  expect(stillBody.status).toBe("dry_run_scheduled");

  await page.goto("/calendar");
  await page.getByRole("button", { name: "agenda" }).click();
  await page.getByRole("button", { name: /Why Redis evicts keys/ }).click();
  const frozenPanel = page.getByRole("dialog", { name: "Review delivery" });
  await expect(frozenPanel).toContainText("Frozen revision v2 stays with this delivery.");
  await expect(frozenPanel).toContainText("Dry run · Nothing goes live");
  await expect(page.getByText("No live deliveries in this range.")).toBeVisible();
  expect(deliveryState()).toMatchObject({
    assetVersion: 3, assetStatus: "draft", approved: false, posts: 1, livePosts: 0,
    v2Narration: frozenNarration, currentNarration: newer,
    delivery: {
      id: deliveryId, status: "dry_run_scheduled", mode: "dry_run",
      asset_version: 2, snapshotVersion: "2", snapshotNarration: frozenNarration,
    },
  });
  await shell(page);
});

function pngSize(buf: Buffer) {
  expect(buf.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))).toBe(true);
  expect(buf.length).toBeGreaterThan(32);
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

function seedExportProject() {
  const script = `
from ulid import ULID
from kural.db.models import Asset, AssetVersion, Project
from kural.db.session import session_scope

docs = {
  "reel": {"reel": {"meta": {"title": "Export reel", "brand": "Gopinath", "handle": "", "slug": "export-reel",
    "category": "Databases", "hashtags": ["#redis"], "voice": "am_michael", "speed": 1.1, "theme": "light"},
    "scenes": [
      {"id": "hook", "type": "title", "headline": "Export reel", "narration": "Export reel hook.", "eyebrow": "Databases", "sub": "Hook"},
      {"id": "explanation", "type": "title", "headline": "Policy", "narration": "Keep the original scene.", "eyebrow": "Databases"},
      {"id": "mechanism", "type": "keypoint", "narration": "Policy matters.", "eyebrow": "Databases", "term": "Policy", "definition": "Policy matters."},
      {"id": "points", "type": "bullets", "narration": "Check the limit.", "title": "What to check",
       "items": [{"label": "Limit", "text": "Read the stored policy."}, {"label": "Signal", "text": "Retry once."}]},
      {"id": "close", "type": "cta", "narration": "Follow for the next note.", "line1": "Redis notes", "line2": "Stay precise.", "follow": "Follow"},
    ]}, "captions": {}},
  "carousel": {"caption": "Export carousel", "hashtags": ["#redis"], "slides": [
    {"kind": "cover", "title": "Cover hook", "body": "Keep this cover.", "alt": "Cover graphic"},
    {"kind": "concept", "title": "Original slide", "body": "Keep this body.", "alt": "Concept graphic"},
    {"kind": "cta", "title": "Close", "body": "Stay precise.", "alt": "Close graphic"}]},
  "image_post": {"template": "quote", "caption": "Export image", "hashtags": ["#redis"], "size": "1080x1350",
    "slide": {"kind": "quote", "title": "Original quote", "body": "Keep this quote.", "alt": "Quote graphic"}},
  "thread": {"posts": [{"text": "1/ Original hook", "media": "none"}, {"text": "2/ Keep this post", "media": "none"}, {"text": "3/ Close", "media": "none"}]},
  "linkedin": {"hook_line": "Original LinkedIn hook", "text": "Keep this LinkedIn body.", "attach": "none"},
  "blog": {"title": "Original blog hook", "slug": "export-blog", "markdown": "Keep this blog body.", "meta_description": "Export blog"},
  "yt_long": {"title": "Original script hook", "description": "Keep this description.",
    "chapters": [{"t": "0:00", "title": "Intro"}],
    "script": [{"title": "Intro", "narration": "Keep this section.", "visual": "title"}],
    "broll_notes": [], "tags": ["redis"]},
  "linkedin_doc": {"title": "Export document", "slides": [
    {"kind": "cover", "title": "Doc cover", "body": "Keep this cover.", "alt": "Doc cover"},
    {"kind": "concept", "title": "Doc slide", "body": "Keep this slide.", "alt": "Doc slide"},
    {"kind": "cta", "title": "Doc close", "body": "Stay precise.", "alt": "Doc close"}]},
  "thumbnail": {"variants": [
    {"hook_text": "Hook one", "layout": "big_text", "format": "youtube"},
    {"hook_text": "Hook two", "layout": "split", "format": "youtube"},
    {"hook_text": "Hook three", "layout": "face_left", "format": "youtube"}], "picked": 0},
}
with session_scope() as db:
    if db.get(Project, "project-export") is None:
        db.add(Project(id="project-export", title="Export project", brief={"formats": list(docs)}))
        db.flush()
        for kind, doc in docs.items():
            asset_id = f"export-{kind}"
            db.add(Asset(id=asset_id, project_id="project-export", kind=kind, status="draft",
                         current_version=1, title=kind))
            db.flush()
            db.add(AssetVersion(id=str(ULID()), asset_id=asset_id, version=1, doc=doc, files=[], created_by="user"))
print("seeded")
`;
  return scratchExec(["exec", "-i", `${project}-api-1`, "python", "-c", script]);
}

async function waitJob(page: Page, jobId: string) {
  await expect.poll(async () => {
    const job = await page.request.get(`/api/jobs/${jobId}`, { maxRedirects: 0 });
    return (await job.json() as { status: string }).status;
  }, { timeout: 540_000, intervals: [500, 1000, 2000] }).toMatch(/done|error/);
  const job = await page.request.get(`/api/jobs/${jobId}`, { maxRedirects: 0 });
  const body = await job.json() as { status: string; error?: string; result?: Record<string, unknown> };
  expect(body.status, body.error).toBe("done");
  return body;
}

test("EDIT-04 · scoped regenerate rewrites one hook and keeps the rest", async ({ studio: page, baseURL }) => {
  test.setTimeout(180_000);
  await page.route(`${baseURL}/api/assets/reel-a/regenerate`, route => route.continue());
  await page.route(`${baseURL}/api/assets/reel-a/regenerate/accept`, route => route.continue());
  const before = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const original = await before.json() as {
    current_version: number;
    doc: { reel: { scenes: { id: string; narration?: string; headline?: string }[] } };
    versions: { version: number; doc: unknown }[];
  };
  const kept = original.doc.reel.scenes[1]?.narration;
  await page.goto("/projects/project-a/drafts");
  await page.getByRole("button", { name: "Regenerate" }).click();
  const dialog = page.getByRole("dialog", { name: /Regenerate/ });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel("Scope").selectOption("0");
  await dialog.getByLabel("Instruction").fill('Change the hook to "SCOPED-HOOK-EDIT-04"');
  await dialog.getByRole("button", { name: "Preview rewrite" }).click();
  await expect(dialog.getByRole("button", { name: "Accept rewrite" })).toBeVisible({ timeout: 60_000 });
  await expect(dialog.locator("pre").nth(1)).toContainText("SCOPED-HOOK-EDIT-04");
  await dialog.getByRole("button", { name: "Accept rewrite" }).click();
  await expect(dialog).toHaveCount(0);
  const after = await page.request.get("/api/assets/reel-a", { maxRedirects: 0 });
  const saved = await after.json() as typeof original;
  expect(saved.current_version).toBe(original.current_version + 1);
  expect(saved.doc.reel.scenes[0]?.narration).toBe("SCOPED-HOOK-EDIT-04");
  expect(saved.doc.reel.scenes[1]?.narration).toBe(kept);
  expect(saved.versions.find(row => row.version === original.current_version)?.doc).toEqual(
    original.versions.find(row => row.version === original.current_version)?.doc ?? original.doc,
  );
});

test("MEDIA-05 · every kind edits, saves, reopens, and exports real artifacts", async ({ studio: page, baseURL }) => {
  test.setTimeout(600_000);
  expect(seedExportProject()).toContain("seeded");
  const kinds = ["reel", "carousel", "image_post", "thread", "linkedin", "blog", "yt_long", "linkedin_doc", "thumbnail"] as const;
  const markers: Record<string, string> = {};
  for (const kind of kinds) {
    await page.route(`${baseURL}/api/assets/export-${kind}/versions`, route => route.continue());
    await page.route(`${baseURL}/api/assets/export-${kind}/approve`, route => route.continue());
    await page.route(`${baseURL}/api/assets/export-${kind}/render`, route => route.continue());
    await page.route(`${baseURL}/api/assets/export-${kind}/export`, route => route.continue());
  }

  await page.goto("/projects/project-export/assets/export-blog/edit");
  await expect(page.locator("h1")).toContainText("Blog");
  const marker = "DISTINCT-BLOG-MEDIA-05";
  await page.getByLabel("Markdown").fill(`Keep this blog body.\n\n${marker}`);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.locator(".revision-bar").getByRole("status")).toHaveText("Saved v2");
  await page.reload();
  await expect(page.getByLabel("Markdown")).toHaveValue(new RegExp(marker));

  for (const kind of kinds) {
    const current = await page.request.get(`/api/assets/export-${kind}`, { maxRedirects: 0 });
    const asset = await current.json() as { current_version: number; doc: Record<string, unknown> };
    const edited = structuredClone(asset.doc);
    const line = `DISTINCT-${kind}-MEDIA-05`;
    markers[kind] = line;
    if (kind === "reel") (edited.reel as { scenes: { narration: string }[] }).scenes[1].narration = line;
    else if (kind === "carousel" || kind === "linkedin_doc") (edited.slides as { title: string }[])[1].title = line.slice(0, 70);
    else if (kind === "image_post") (edited.slide as { title: string }).title = line.slice(0, 70);
    else if (kind === "thread") (edited.posts as { text: string }[])[1].text = line;
    else if (kind === "linkedin") edited.text = line;
    else if (kind === "blog") edited.markdown = `${String(edited.markdown ?? "")}\n${line}`;
    else if (kind === "yt_long") (edited.script as { narration: string }[])[0].narration = line;
    else (edited.variants as { hook_text: string }[])[0].hook_text = line;
    const saved = await page.request.post(`/api/assets/export-${kind}/versions`, {
      data: { doc: edited, expected_version: asset.current_version }, maxRedirects: 0,
    });
    expect(saved.ok(), await saved.text()).toBe(true);
    const reopened = await page.request.get(`/api/assets/export-${kind}`, { maxRedirects: 0 });
    const reopenedBody = await reopened.json() as { current_version: number; doc: unknown };
    expect(JSON.stringify(reopenedBody.doc)).toContain(kind === "carousel" || kind === "linkedin_doc" || kind === "image_post" ? line.slice(0, 70) : line);
    const approved = await page.request.post(`/api/assets/export-${kind}/approve`, {
      data: { expected_version: reopenedBody.current_version }, maxRedirects: 0,
    });
    expect(approved.ok(), await approved.text()).toBe(true);
    if (["thread", "linkedin", "blog", "yt_long"].includes(kind)) {
      const exported = await page.request.post(`/api/assets/export-${kind}/export`, {
        data: { expected_version: reopenedBody.current_version }, maxRedirects: 0,
      });
      expect(exported.ok(), await exported.text()).toBe(true);
      const payload = await exported.json() as { files?: { path?: string; url?: string }[] };
      expect(payload.files?.length, `${kind} export returned no files`).toBeGreaterThan(0);
      let found = false;
      for (const file of payload.files ?? []) {
        expect(file.url).toBeTruthy();
        const downloaded = await page.request.get(file.url!, { maxRedirects: 0 });
        expect(downloaded.ok(), `${kind} missing ${file.path}`).toBe(true);
        const text = await downloaded.text();
        expect(text.length).toBeGreaterThan(0);
        if (text.includes(line) || text.includes(marker)) found = true;
      }
      expect(found, `${kind} text export missed the edited line`).toBe(true);
    } else {
      const missing = await page.request.post(`/api/assets/export-${kind}/export`, {
        data: { expected_version: reopenedBody.current_version }, maxRedirects: 0,
      });
      expect(missing.status(), `${kind} export succeeded without artifacts`).toBe(409);
      const rendered = await page.request.post(`/api/assets/export-${kind}/render`, {
        data: { expected_version: reopenedBody.current_version }, maxRedirects: 0,
      });
      expect(rendered.ok(), await rendered.text()).toBe(true);
      const jobId = (await rendered.json() as { job_id: string }).job_id;
      await waitJob(page, jobId);
      const exported = await page.request.post(`/api/assets/export-${kind}/export`, {
        data: { expected_version: reopenedBody.current_version }, maxRedirects: 0,
      });
      expect(exported.ok(), await exported.text()).toBe(true);
      const payload = await exported.json() as { files?: { path?: string; url?: string; kind?: string }[] };
      expect(payload.files?.length, `${kind} render produced no files`).toBeGreaterThan(0);
      let sawPng = false;
      let sawPdf = false;
      let sawMp4 = false;
      for (const file of payload.files ?? []) {
        if (!file.url || String(file.path ?? "").endsWith(".zip")) continue;
        const downloaded = await page.request.get(file.url, { maxRedirects: 0 });
        expect(downloaded.ok(), `${kind} missing artifact ${file.path}`).toBe(true);
        const buf = Buffer.from(await downloaded.body());
        expect(buf.length, `${kind} empty artifact ${file.path}`).toBeGreaterThan(8);
        if (String(file.path ?? "").endsWith(".png") || file.kind === "png") {
          const size = pngSize(buf);
          expect(size.width).toBeGreaterThan(100);
          expect(size.height).toBeGreaterThan(100);
          sawPng = true;
        } else if (String(file.path ?? "").endsWith(".pdf") || file.kind === "pdf") {
          expect(buf.subarray(0, 4).toString()).toBe("%PDF");
          sawPdf = true;
        } else if (String(file.path ?? "").endsWith(".mp4") || file.kind === "mp4") {
          expect(buf.includes(Buffer.from("ftyp"))).toBe(true);
          sawMp4 = true;
        }
      }
      if (kind === "reel") expect(sawMp4).toBe(true);
      else expect(sawPng).toBe(true);
      if (kind === "carousel" || kind === "linkedin_doc") expect(sawPdf).toBe(true);
    }
  }
});

