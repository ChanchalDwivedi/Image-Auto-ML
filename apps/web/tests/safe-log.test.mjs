import test from "node:test";
import assert from "node:assert/strict";
import { safeLogField, safeLogPath } from "../src/lib/security/safe-log.ts";

test("safe log fields replace control characters and delimiters", () => {
  assert.equal(safeLogField("bad\r\nstatus=200 secret"), "bad__status_200_secret");
});

test("safe log fields are bounded", () => {
  assert.equal(safeLogField("x".repeat(100), 12), "x".repeat(12));
});

test("safe log paths cannot introduce another log line", () => {
  const value = safeLogPath(["v1", "projects", "bad\npath", "models"]);
  assert.equal(value, "v1/projects/bad_path/models");
  assert.equal(value.includes("\n"), false);
});
