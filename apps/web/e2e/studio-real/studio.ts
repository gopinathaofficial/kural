import { expect, test as base, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

export const A = "Why Redis evicts keys";
export const B = "Why Redis expires keys";
export const quoteA = "Eviction depends on memory policy.";
export const quoteB = "A TTL sets an expiry deadline.";
export const project = process.env.KURAL_STUDIO_PROJECT ?? "";
const lostResponse = new WeakSet<Page>();
const templateFont = /^\/s\/(inter|spacegrotesk|jetbrainsmono|manrope|sora|ibmplexsans|ibmplexmono)\/v\d+\/[\w-]+\.woff2$/;

export function expectLostResponse(page: Page) {
  lostResponse.add(page);
}

export const test = base.extend<{ studio: Page }>({
  studio: async ({ page, baseURL }, runTest) => {
    if (!baseURL?.match(/^http:\/\/127\.0\.0\.1:\d+$/) || !/^kural_studio_[a-f0-9]{20}$/.test(project)) {
      throw new Error("Run python3 scripts/studio.py test from the repo root. No fallback to personal services.");
    }
    const marker = await page.request.get("/__studio.json", { maxRedirects: 0 });
    expect(await marker.json()).toMatchObject({ project });
    const response = await page.request.get("/api/runs/run-a", { maxRedirects: 0 });
    expect(await response.json()).toMatchObject({ id: "run-a", topic: A, sources: [{ excerpt: quoteA }] });

    const errors: string[] = [];
    const before = process.env.KURAL_STUDIO_MODE === "before";
    const localFonts = new Set<string>();
    await page.clock.setFixedTime(new Date("2026-12-20T05:00:00Z"));
    await page.context().route("**/*", async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      // Remotion eagerly loads its template font registry even on the Home page.
      // Answer only those exact font requests locally. Never allow external traffic.
      if (req.method() === "GET" && url.origin === "https://fonts.gstatic.com" &&
          !url.search && templateFont.test(url.pathname)) {
        const face = url.pathname.includes("mono/") ? "DejaVuSansMono.ttf" : "DejaVuSans.ttf";
        localFonts.add(`${url.pathname.split("/")[2]} → ${face}`);
        return route.fulfill({
          path: `/usr/share/fonts/truetype/dejavu/${face}`,
          contentType: "font/ttf",
          headers: { "access-control-allow-origin": baseURL },
        });
      }
      if (url.origin !== baseURL || url.searchParams.has("fixtures") || req.method() !== "GET") {
        errors.push(`Blocked ${req.method()} ${url.origin}${url.pathname}`);
        return route.abort();
      }
      await route.continue();
    });
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (msg) => {
      if (msg.type() !== "error") return;
      if (msg.text().includes("net::ERR_FAILED") && msg.location().url === `${baseURL}/api/projects`
          && lostResponse.delete(page)) return;
      errors.push(msg.text());
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(`${r.status()} ${r.url()}`);
    });
    await runTest(page);
    if (localFonts.size) {
      await test.info().attach("local-template-fonts", { body: [...localFonts].sort().join("\n"), contentType: "text/plain" });
    }
    if (before) {
      await test.info().attach("before-diagnostics", { body: JSON.stringify(errors), contentType: "application/json" });
    } else {
      // The rendered shell exposes the actual fixturesEnabled() decision.
      await expect(page.locator(".studio-shell")).toHaveAttribute("data-mode", "live");
      expect(errors).toEqual([]);
    }
  },
});

export async function capture(page: Page, milestone: "M0" | "M2", screen: string) {
  const { width, height } = page.viewportSize()!;
  const dir = path.resolve("../../test-results/kural", milestone);
  await mkdir(dir, { recursive: true });
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, (img) => img.decode()));
  });
  const file = path.join(dir, `${screen}-${width}x${height}.png`);
  await page.screenshot({ path: file, animations: "disabled" });
  await test.info().attach(screen, { path: file, contentType: "image/png" });
}

export { expect };
