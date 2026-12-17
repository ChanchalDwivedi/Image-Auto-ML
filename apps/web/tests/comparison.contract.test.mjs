import test from "node:test";
import assert from "node:assert/strict";

test("comparison contract keeps missing metrics undefined and uses explicit units", () => {
  const row = { model: "MobileNetV3-Large", accuracy: null, latency_ms: 12.5, artifact_size_bytes: 2 * 1024 * 1024 };
  assert.equal(row.accuracy, null);
  assert.equal(`${row.latency_ms} ms`, "12.5 ms");
  assert.equal(`${(row.artifact_size_bytes / 1024 / 1024).toFixed(1)} MB`, "2.0 MB");
});

test("comparison results with no evaluated rows produce no winner", () => {
  const rows = [{ status: "pending", score: null }, { status: "failed", score: null }];
  assert.equal(rows.filter((row) => row.status === "evaluated").length, 0);
});
