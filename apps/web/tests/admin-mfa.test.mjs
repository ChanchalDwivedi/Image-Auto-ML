import test from "node:test";
import assert from "node:assert/strict";
import { requiresAdminMfa } from "../src/lib/auth/admin-mfa.ts";

test("administrator without a ready MFA session must be routed through MFA", () => {
  assert.equal(requiresAdminMfa({ is_admin: true, aal: "aal1", has_verified_totp: true, admin_access_ready: false }), true);
  assert.equal(requiresAdminMfa({ is_admin: true, aal: null, has_verified_totp: false, admin_access_ready: false }), true);
});

test("regular users keep their existing AAL1 flow", () => {
  assert.equal(requiresAdminMfa({ is_admin: false, aal: "aal1", has_verified_totp: false, admin_access_ready: true }), false);
});

test("admin AAL2 is accepted only when the server context says access is ready", () => {
  assert.equal(requiresAdminMfa({ is_admin: true, aal: "aal2", has_verified_totp: true, admin_access_ready: true }), false);
  assert.equal(requiresAdminMfa({ is_admin: true, aal: "aal2", has_verified_totp: false, admin_access_ready: false }), true);
  assert.equal(requiresAdminMfa(null), false);
});
