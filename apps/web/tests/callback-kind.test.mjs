import assert from "node:assert/strict";
import test from "node:test";
import { callbackKind } from "../src/lib/auth/callback-kind.ts";

test("callback accepts shaped OAuth and email action inputs", () => {
  assert.equal(callbackKind("oauth_code-123", null, null), "oauth");
  assert.equal(callbackKind("email_code-123", null, "email"), "email");
  assert.equal(callbackKind(null, "a".repeat(64), "email"), "email");
  assert.equal(callbackKind(null, "b".repeat(64), "recovery"), "recovery");
});

test("callback rejects empty, malformed, oversized and ambiguous action inputs", () => {
  assert.equal(callbackKind("", null, "recovery"), "invalid");
  assert.equal(callbackKind("bad code", null, "recovery"), "invalid");
  assert.equal(callbackKind("a".repeat(2049), null, "recovery"), "invalid");
  assert.equal(callbackKind(null, "a".repeat(63), "email"), "invalid");
  assert.equal(callbackKind(null, "z".repeat(64), "recovery"), "invalid");
  assert.equal(callbackKind("code-123", "a".repeat(64), "recovery"), "invalid");
});
