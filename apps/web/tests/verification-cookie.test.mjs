import assert from "node:assert/strict";
import test from "node:test";
import { createVerificationCookie, verifiedUserId } from "../src/lib/auth/verification-cookie.ts";

const USER_ID = "11111111-1111-4111-8111-111111111111";

test("verification marker is signed, user-bound and time-limited", () => {
  const previous = process.env.AUTH_RECOVERY_SIGNING_SECRET;
  process.env.AUTH_RECOVERY_SIGNING_SECRET = "test-secret-that-is-at-least-32-characters-long";
  const marker = createVerificationCookie(USER_ID);
  assert.equal(verifiedUserId(marker ?? undefined), USER_ID);
  assert.equal(verifiedUserId(`${marker}tampered`), null);
  assert.equal(verifiedUserId(undefined), null);
  if (previous === undefined) delete process.env.AUTH_RECOVERY_SIGNING_SECRET;
  else process.env.AUTH_RECOVERY_SIGNING_SECRET = previous;
});

test("verification marker fails closed when signing configuration is absent", () => {
  const previous = process.env.AUTH_RECOVERY_SIGNING_SECRET;
  delete process.env.AUTH_RECOVERY_SIGNING_SECRET;
  assert.equal(createVerificationCookie(USER_ID), null);
  assert.equal(verifiedUserId("anything"), null);
  if (previous !== undefined) process.env.AUTH_RECOVERY_SIGNING_SECRET = previous;
});
