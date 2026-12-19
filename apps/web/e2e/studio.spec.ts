import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const ROUTES = [
  "/",
  "/ideas",
  "/research",
  "/calendar",
  "/create",
  "/projects",
  "/editor",
  "/autoedit",
  "/posts",
  "/voice",
  "/media",
  "/queue",
  "/analytics",
  "/inbox",
  "/brand",
  "/kb",
  "/connections",
  "/settings",
];

test.describe("studio smoke", () => {
  test("visits every nav route without console errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    for (const path of ROUTES) {
      await page.goto(`${path}?fixtures=1`);
      await expect(page.getByRole("navigation", { name: "Primary" })).toBeVisible();
      await expect(page.locator("main")).toBeVisible();
    }
    const filtered = errors.filter(
      (item) => !item.includes("Failed to load") && !item.includes("net::ERR") && !item.includes("404"),
    );
    expect(filtered, filtered.join("\n")).toEqual([]);
  });

  test("exercises palette, ideas, editor, posts, calendar, and copilot", async ({ page }) => {
    await page.goto("/?fixtures=1");
    await page.getByRole("button", { name: /Search or jump/ }).click();
    await expect(page.getByPlaceholder("Search pages and actions…")).toBeVisible();
    await page.keyboard.press("Escape");

    await page.goto("/ideas?fixtures=1");
    await expect(page.getByRole("heading", { name: "Ideas" })).toBeVisible();
    const card = page.locator("[data-idea-id], article, li").first();
    if (await card.count()) {
      await card.hover();
    }

    await page.goto("/editor?fixtures=1");
    await expect(page.getByRole("heading", { name: "Editor" })).toBeVisible();
    const play = page.getByRole("button", { name: /play/i });
    if (await play.count()) {
      await play.first().click();
    }

    await page.goto("/posts?fixtures=1");
    await expect(page.getByText("No posts yet")).toBeVisible();

    await page.goto("/calendar?fixtures=1");
    await expect(page.getByRole("heading", { name: "Calendar" })).toBeVisible();

    await page.getByRole("button", { name: "Copilot" }).click();
    await page.getByPlaceholder("Ask Copilot").fill("Show analytics overview");
    await page.getByRole("button", { name: "Send" }).click();
  });
});

test.describe("accessibility", () => {
  for (const path of ["/", "/editor", "/voice", "/calendar"]) {
    test(`axe ${path}`, async ({ page }) => {
      await page.goto(`${path}?fixtures=1`);
      const results = await new AxeBuilder({ page }).analyze();
      const serious = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
      expect(serious, JSON.stringify(serious, null, 2)).toEqual([]);
    });
  }
});
