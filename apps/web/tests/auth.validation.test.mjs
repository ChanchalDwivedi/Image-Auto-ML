import assert from "node:assert/strict";
import test from "node:test";
import { registerSchema, resetSchema, loginRequestSchema, emailSchema, maskEmail, passwordStrength } from "../src/lib/auth/validation.ts";
import { safeNextPath } from "../src/lib/auth/redirect.ts";
import { callbackErrorPath, callbackKind } from "../src/lib/auth/callback-kind.ts";

test("registration trims identity fields but preserves long passwords exactly", () => {
  const password = "a long passphrase with spaces and symbols!";
  const result = registerSchema.parse({ fullName: "  Ada Example  ", email: "  ADA@example.technology  ", password, confirmPassword: password, termsAccepted: true });
  assert.equal(result.fullName, "Ada Example");
  assert.equal(result.email, "ada@example.technology");
  assert.equal(result.password, password);
  assert.equal(passwordStrength(password), "strong");
});

test("password match, length and terms are enforced without truncation", () => {
  assert.equal(resetSchema.safeParse({ password: "short", confirmPassword: "short" }).success, false);
  assert.equal(resetSchema.safeParse({ password: "long enough password", confirmPassword: "different password" }).success, false);
  const veryLong = "a".repeat(500);
  assert.equal(resetSchema.parse({ password: veryLong, confirmPassword: veryLong }).password.length, 500);
  assert.equal(registerSchema.safeParse({ fullName: "Ada", email: "ada@example.org", password: "long enough password", confirmPassword: "long enough password", termsAccepted: false }).success, false);
});

test("login API payload requires a bounded non-empty CAPTCHA token", () => {
  const credentials = { email: "person@example.org", password: "correct horse battery staple" };
  assert.equal(loginRequestSchema.safeParse(credentials).success, false);
  assert.equal(loginRequestSchema.safeParse({ ...credentials, captchaToken: " " }).success, false);
  assert.equal(loginRequestSchema.safeParse({ ...credentials, captchaToken: "turnstile-test-token" }).success, true);
  assert.equal(loginRequestSchema.safeParse({ ...credentials, captchaToken: "x".repeat(2049) }).success, false);
});

test("email validation accepts valid domains and rejects malformed input", () => {
  assert.equal(emailSchema.safeParse("name@example.technology").success, true);
  assert.equal(emailSchema.safeParse("name@example.in").success, true);
  assert.equal(emailSchema.safeParse("name@not-a-domain").success, false);
  assert.equal(maskEmail("ada@example.org"), "a••@example.org");
});

test("auth continuation remains internal to dashboard", () => {
  for (const unsafe of ["https://other.example", "//other.example", "/\\other.example", "/login", "/dashboard/../../evil", "javascript:alert(1)"]) {
    assert.equal(safeNextPath(unsafe), "/dashboard");
  }
  assert.equal(safeNextPath("/dashboard?tab=projects"), "/dashboard?tab=projects");
});

test("only a recovery token hash can open the recovery session", () => {
  assert.equal(callbackKind("normal-code", null, "recovery"), "recovery");
  assert.equal(callbackKind(null, "recovery-hash", "recovery"), "recovery");
  assert.equal(callbackKind("oauth-code", null, null), "oauth");
  assert.equal(callbackKind(null, "b".repeat(64), "email"), "email");
  assert.equal(callbackKind(null, "a".repeat(64), "email"), "email");
  assert.equal(callbackKind(null, "a".repeat(63), "email"), "invalid");
  assert.equal(callbackKind(null, "z".repeat(64), "recovery"), "invalid");
  assert.equal(callbackKind("", null, "recovery"), "invalid");
  assert.equal(callbackKind("code", "hash", "recovery"), "invalid");
  assert.equal(callbackErrorPath(null), "/login?state=oauth-error");
  assert.equal(callbackErrorPath("recovery"), "/reset-password?state=invalid");
});
