import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { A, B, capture, expect, quoteA, test } from "./studio";

// Actuals only: screenshot assertions belong here only after human visual acceptance.
const screens: Record<string, (page: Page) => Promise<void>> = {
  "home-work": async page => {
    await page.goto("/");
    await expect(page.locator("h1")).toHaveText("Home");
    await expect(page.getByRole("main")).toContainText("Redis");
    await expect(page.getByRole("link", { name: "Continue editing" })).toBeVisible();
  },
  "projects-filtered": async page => {
    await page.goto("/projects?q=evicts");
    await expect(page.getByRole("searchbox")).toHaveValue("evicts");
    await expect(page.getByRole("link", { name: A })).toBeVisible();
    await expect(page.getByRole("link", { name: B })).toHaveCount(0);
  },
  "research-evidence": async page => {
    await page.goto("/projects/project-a/research/run-a");
    await expect(page.locator("h1")).toHaveText(A);
    await page.getByRole("button", { name: "Evidence 1" }).click();
    await expect(page).toHaveURL(/claim=claim-0&source=ref-0/);
    await expect(page.locator("blockquote")).toHaveText(quoteA);
  },
  "reel-scene-2": async page => {
    await page.goto("/projects/project-a/assets/reel-a/edit");
    await expect(page.locator("h1")).toContainText(A);
    const scene = page.locator(".scene-row").filter({ hasText: /explanation/i });
    await scene.click();
    await expect(scene).toHaveAttribute("aria-pressed", "true");
    await expect(page).toHaveURL(/scene=explanation/);
    const scrub = page.getByRole("slider", { name: "Scrub preview" });
    await expect(scrub).toHaveValue("72");
    await page.keyboard.press("k");
    await page.keyboard.press("l"); // One second into scene 2, after title animation.
    await expect(scrub).toHaveValue("102");
    const words = page.locator('[data-anim="hlWord"]');
    await expect(words).toHaveText(["Policy", "v2"]);
    await expect(words.last()).toHaveCSS("opacity", "1");
    const preview = page.locator(".composition");
    await expect(preview).toBeInViewport({ ratio: 0.99 });
    const rect = await preview.boundingBox();
    expect(rect!.width / rect!.height).toBeCloseTo(9 / 16, 2);
    await expect(page.getByRole("button", { name: "Pause", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Review v2" })).toBeInViewport();
  },
};

for (const [width, height] of [[1440, 900], [1024, 768], [390, 844]]) {
  for (const [name, open] of Object.entries(screens)) {
    test(`M2 · ${name} ${width}×${height}`, async ({ studio: page }) => {
      await page.setViewportSize({ width, height });
      await open(page);
      await expect(page.locator(".studio-shell")).toHaveAttribute("data-mode", "live");
      await expect(page.locator(".skeleton")).toHaveCount(0);
      await capture(page, "M2", name);
      // A modal evidence sheet makes the background inert, not a second document.
      await expect(page.locator("main")).toHaveCount(1);
      await expect(page.locator("h1")).toHaveCount(1);
      await expect(page.locator('nav[aria-label="Primary"]')).toHaveCount(1);
      await expect(page.locator('header[aria-label="Studio toolbar"]')).toHaveCount(1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      const { violations } = await new AxeBuilder({ page }).analyze();
      const severe = violations.filter(v => v.impact === "serious" || v.impact === "critical");
      await test.info().attach("axe", { body: JSON.stringify(violations), contentType: "application/json" });
      expect(severe.map(v => `${v.id}: ${v.nodes.map(node => node.target).join(", ")}`)).toEqual([]);
    });
  }
}
