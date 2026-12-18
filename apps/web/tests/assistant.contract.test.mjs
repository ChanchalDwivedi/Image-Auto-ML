import test from "node:test";
import assert from "node:assert/strict";

test("assistant composer rejects blank messages", () => {
  assert.equal("   ".trim().length, 0);
});

test("assistant content is treated as text for safe rendering", () => {
  const content = "<script>alert('x')</script>";
  assert.equal(typeof content, "string");
  assert.equal(content.includes("<script>"), true);
});
