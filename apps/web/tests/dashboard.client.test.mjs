import assert from "node:assert/strict";
import test from "node:test";
import { dashboardRequest, DashboardApiError, deleteProject, displayStatus, renameProject } from "../src/lib/dashboard/client-api.ts";
import { modelExportProxyPath } from "../src/lib/dashboard/export-proxy-path.ts";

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

test("project lifecycle helpers use the dedicated rename and deletion contracts", async () => {
  const previous = globalThis.fetch;
  const seen = [];
  globalThis.fetch = async (url, options) => {
    seen.push({ url, options });
    return new Response(JSON.stringify({ id: "project", name: "Renamed", revision: 4, state: "cleanup_pending", project_id: "project" }), { status: 200 });
  };
  try {
    await renameProject("project-id", 3, "Renamed");
    await deleteProject("project-id", 4, "Renamed");
    assert.equal(seen[0].url, "/dashboard/api/v1/projects/project-id/rename");
    assert.deepEqual(JSON.parse(seen[0].options.body), { expected_revision: 3, name: "Renamed" });
    assert.equal(seen[1].url, "/dashboard/api/v1/projects/project-id?expected_revision=4");
    assert.equal(seen[1].options.headers["X-Confirm-Project-Name"], "Renamed");
    assert.deepEqual(JSON.parse(seen[1].options.body), {});
  } finally { globalThis.fetch = previous; }
});

test("model export proxy allows architecture names, polling, and ZIP downloads", () => {
  const projectId = "11111111-1111-4111-8111-111111111111";
  const runId = "22222222-2222-4222-8222-222222222222";
  const base = ["v1", "projects", projectId, "models", "MobileNetV3-Large", runId, "exports"];
  assert.equal(modelExportProxyPath(base, "POST"), `/api/${base.join("/")}`);
  assert.equal(modelExportProxyPath(base, "GET"), `/api/${base.join("/")}`);
  assert.equal(modelExportProxyPath([...base, "download"], "GET"), `/api/${[...base, "download"].join("/")}`);
  assert.equal(modelExportProxyPath([...base, "status"], "GET"), `/api/${[...base, "status"].join("/")}`);
  assert.equal(modelExportProxyPath([...base, "download"], "POST"), null);
  assert.equal(modelExportProxyPath([...base.slice(0, 5), "not-a-run-id", "exports"], "GET"), null);
});
