import test from "node:test";
import assert from "node:assert/strict";
import { canManageAdminRoles } from "../src/lib/dashboard/admin-access.ts";

test("admin role controls fail closed unless the server grants the capability", () => {
  assert.equal(canManageAdminRoles({ can_manage_roles: true }), true);
  assert.equal(canManageAdminRoles({ can_manage_roles: false }), false);
  assert.equal(canManageAdminRoles({}), false);
  assert.equal(canManageAdminRoles(undefined), false);
  assert.equal(canManageAdminRoles(null), false);
});
