import assert from "node:assert/strict";
import test from "node:test";
import { createRecoveryCookie, validRecoveryCookie } from "../src/lib/auth/recovery-cookie.ts";

test("recovery marker is bound to the user, signed and short lived", () => {
  const previous = process.env.AUTH_RECOVERY_SIGNING_SECRET;
  process.env.AUTH_RECOVERY_SIGNING_SECRET = "unit-test-only-secret-value-at-least-32-chars";
  const now = Date.now;
  try {
    const marker = createRecoveryCookie("user-one");
    assert.ok(marker);
    assert.equal(validRecoveryCookie(marker, "user-one"), true);
    assert.equal(validRecoveryCookie(marker, "user-two"), false);
    assert.equal(validRecoveryCookie(`${marker.slice(0, -1)}${marker.endsWith("0") ? "1" : "0"}`, "user-one"), false);
    Date.now = () => now() + 601_000;
    assert.equal(validRecoveryCookie(marker, "user-one"), false);
  } finally {
    Date.now = now;
    if (previous === undefined) delete process.env.AUTH_RECOVERY_SIGNING_SECRET;
    else process.env.AUTH_RECOVERY_SIGNING_SECRET = previous;
  }
});
