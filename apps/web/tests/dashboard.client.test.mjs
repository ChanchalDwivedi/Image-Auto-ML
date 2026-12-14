import assert from "node:assert/strict";
import test from "node:test";
import { dashboardRequest, DashboardApiError, displayStatus } from "../src/lib/dashboard/client-api.ts";

test("dashboard requests use only same-origin proxy with private response caching disabled", async () => {
  const previous = globalThis.fetch;
  let seen;
  globalThis.fetch = async (url, options) => {
    seen = { url, options };
    return new Response(JSON.stringify({ total: 0 }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  try {
    assert.deepEqual(await dashboardRequest("projects?search=cat"), { total: 0 });
    assert.equal(seen.url, "/dashboard/api/v1/projects?search=cat");
    assert.equal(seen.options.credentials, "same-origin");
    assert.equal(seen.options.cache, "no-store");
    assert.equal(seen.options.headers, undefined);
  } finally { globalThis.fetch = previous; }
});

test("dashboard proxy failures become safe user messages", async () => {
  const previous = globalThis.fetch;
  globalThis.fetch = async () => new Response("private upstream details", { status: 503 });
  try {
    await assert.rejects(dashboardRequest("profile"), (error) => error instanceof DashboardApiError &&
      error.status === 503 && !error.message.includes("private upstream"));
    assert.equal(displayStatus("partially_completed"), "Partially Completed");
  } finally { globalThis.fetch = previous; }
});
