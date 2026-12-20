import { defineConfig } from "@playwright/test";

const mode = process.env.KURAL_STUDIO_MODE;
const isolated = Boolean(mode || process.argv.some((arg) => arg.includes("studio-real")));
const realSpec = mode === "before" ? "before" : mode === "capture" ? "capture" : "journeys";

export default defineConfig({
  testDir: "./e2e",
  outputDir: isolated ? `test-results/${realSpec}` : "test-results/fixtures",
  timeout: isolated ? 90_000 : 30_000,
  workers: isolated ? 1 : undefined,
  fullyParallel: false,
  retries: 0,
  use: { trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: !isolated ? [
    {
      name: "fixtures",
      testIgnore: /studio-real\//,
      use: { baseURL: "http://127.0.0.1:4173" },
    },
  ] : [
    {
      name: "studio-real",
      testMatch: `**/studio-real/${realSpec}.spec.ts`,
      use: {
        baseURL: process.env.KURAL_STUDIO_URL,
        browserName: "chromium",
        viewport: { width: 1440, height: 900 },
        timezoneId: "Asia/Kolkata",
        locale: "en-US",
        deviceScaleFactor: 1,
        reducedMotion: "reduce",
        serviceWorkers: "block",
        trace: mode === "before" ? "on" : "retain-on-failure",
      },
    },
  ],
  webServer: isolated ? undefined : {
    command: "npm run dev -- --host 127.0.0.1 --port 4173 --strictPort",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      VITE_USE_FIXTURES: "1",
      // An unhandled fixture request must never fall through to the personal API.
      VITE_API_PROXY: "http://127.0.0.1:1",
    },
  },
});
