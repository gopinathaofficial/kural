import { A, B, capture, expect, quoteA, test } from "./studio";

// Historical evidence only. Never run this as a visual expectation or against a dev server.
test("M0 · original Home, Research, duplicate shell and editor", async ({ studio: page }) => {
  await page.goto("/");
  await expect(page.locator('a[href="/runs/run-a"]')).toContainText(A);
  await expect(page.locator('a[href="/runs/run-b"]')).toContainText(B);
  await capture(page, "M0", "home-work");

  await page.goto("/research");
  const row = page.locator('a[href="/runs/run-a"]');
  await expect(row).toHaveText(A);
  await expect(page.locator('a[href="/runs/last-match"]')).toBeAttached();
  await capture(page, "M0", "research-list");

  await row.click();
  await expect(page.getByRole("heading", { name: A })).toBeVisible();
  await expect(page.locator("main")).toHaveCount(2);
  await capture(page, "M0", "run-opened");
  await page.getByRole("tab", { name: "Research" }).click();
  await expect(page.getByText(quoteA)).toBeVisible();
  await capture(page, "M0", "run-research");

  await page.goto("/editor/script/script-a-2");
  await expect(page.getByRole("button", { name: /explanation/ }).first()).toBeVisible();
  await page.keyboard.press("k");
  await page.keyboard.press("l"); // Paused, frame 30, past the pre-roll.
  await expect(page.getByText(A, { exact: true }).first()).toBeVisible();
  await capture(page, "M0", "editor-reel");
});
