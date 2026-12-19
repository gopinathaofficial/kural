import { expect, test } from "@playwright/test";

test("create a run, edit a scene, approve, and dry-run publish", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Runs" })).toBeVisible();

  await page.getByRole("link", { name: "New run" }).first().click();
  await page.getByLabel("Topic").fill("How does a hash map work");
  await page.getByRole("button", { name: "Create run" }).click();

  await expect(page.getByTestId("event-timeline")).toBeVisible();
  await expect(page.getByText("fact_checker").first()).toBeVisible();
  await expect(page.getByText("Paused for script approval")).toBeVisible();

  await page.getByRole("tab", { name: "Script" }).click();
  const narration = page.getByLabel("Narration");
  await expect(narration).toBeVisible();
  await narration.fill("A hash map stores each key in a bucket chosen by its hash.");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByTestId("script-notice")).toHaveText("Saved");

  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("awaiting publish approval")).toBeVisible();

  await page.getByRole("tab", { name: "Video" }).click();
  await expect(page.getByTestId("reel-video")).toBeVisible();

  await page.getByRole("tab", { name: "Publish" }).click();
  await page.getByRole("button", { name: "Approve & Publish" }).click();
  await expect(page.getByTestId("publish-result")).toHaveText("Dry-run publish succeeded");
});
