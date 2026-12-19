import { createFixtureClient } from "./fixtures";
import { createHttpClient } from "./http";
import type { KuralClient } from "./types";

const FIXTURE_KEY = "kural_fixtures";

export function fixturesEnabled(): boolean {
  const envFlag = import.meta.env.VITE_USE_FIXTURES;
  if (envFlag === "1" || envFlag === "true") return true;
  if (typeof window === "undefined") return false;
  const query = new URLSearchParams(window.location.search).get("fixtures");
  if (query === "1" || query === "true") {
    sessionStorage.setItem(FIXTURE_KEY, "1");
    return true;
  }
  return sessionStorage.getItem(FIXTURE_KEY) === "1";
}

let cached: { fixtures: boolean; client: KuralClient } | null = null;

export function getClient(): KuralClient {
  const fixtures = fixturesEnabled();
  if (!cached || cached.fixtures !== fixtures) {
    cached = { fixtures, client: fixtures ? createFixtureClient() : createHttpClient() };
  }
  return cached.client;
}
