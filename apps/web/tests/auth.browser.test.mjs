import assert from "node:assert/strict";
import test from "node:test";
import { chromium } from "@playwright/test";

const baseUrl = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
let browser;

test.before(async () => { browser = await chromium.launch({ channel: "chrome", headless: true }); });
test.after(async () => { await browser?.close(); });

async function isAuthUnconfigured(page) {
  return (await page.getByText("Authentication is not configured on this site.", { exact: false }).count()) > 0;
}

test("auth routes render configured or honest unconfigured states and recovery errors", async () => {
  const page = await browser.newPage();
  const routes = [
    ["/login", "Welcome back"], ["/register", "Create your account"],
    ["/forgot-password", "Reset your password"], ["/verify-email", "Verify your email"],
    ["/reset-password", "Choose a new password"],
  ];
  for (const [route, heading] of routes) {
    const response = await page.goto(`${baseUrl}${route}`);
    assert.equal(response?.status(), 200, route);
    assert.equal(await page.locator("h1").innerText(), heading);
  }
  const unconfigured = await isAuthUnconfigured(page);
  if (unconfigured) {
    assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).isVisible(), true);
  } else {
    assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).count(), 0);
  }
  await page.goto(`${baseUrl}/verify-email?state=invalid`);
  const invalidVerification = page.getByText("This verification link is invalid, expired, or already used.", { exact: false });
  assert.equal(await invalidVerification.count() > 0, true);
  await page.goto(`${baseUrl}/verify-email?state=verified`);
  assert.equal(await page.getByText("Email verified successfully!", { exact: true }).count(), 0);
  assert.equal(await page.getByRole("button", { name: "Resend verification email" }).count(), 1);
  await page.close();
});

test("registration fields, independent eyes, strength and consent remain accessible", async () => {
  const page = await browser.newPage({ viewport: { width: 320, height: 740 } });
  await page.goto(`${baseUrl}/register`);
  assert.equal(await page.locator(".auth-card").isVisible(), true);
  const unconfigured = await isAuthUnconfigured(page);
  assert.equal(await page.getByRole("button", { name: "Create account" }).isDisabled(), unconfigured);
  const googleButton = page.getByRole("button", { name: "Continue with Google" });
  assert.equal(await googleButton.isDisabled(), true);
  await page.getByLabel("Password", { exact: true }).fill("long enough Passphrase 123!");
  await page.getByLabel("Confirm password", { exact: true }).fill("different passphrase");
  await page.getByRole("button", { name: "Show password", exact: true }).click();
  assert.equal(await page.getByLabel("Password", { exact: true }).getAttribute("type"), "text");
  assert.equal(await page.getByLabel("Confirm password", { exact: true }).getAttribute("type"), "password");
  await page.getByRole("button", { name: "Show confirm password" }).click();
  assert.equal(await page.getByLabel("Confirm password", { exact: true }).getAttribute("type"), "text");
  assert.match(await page.locator(".password-strength").innerText(), /Strong strength estimate/);
  await page.getByLabel(/I acknowledge the Terms draft/).check();
  assert.equal(await googleButton.isDisabled(), unconfigured);
  await page.getByRole("button", { name: "Create account" }).click();
  assert.equal(await page.getByText("Enter your full name.", { exact: true }).count() > 0, true);
  assert.equal(await page.getByText("Enter a valid email address.", { exact: true }).count() > 0, true);
  assert.equal(await page.getByText("Passwords do not match.", { exact: true }).count() > 0, true);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.close();
});

test("protected dashboard redirects and callback never follows external next", async () => {
  const page = await browser.newPage();
  await page.goto(`${baseUrl}/dashboard`);
  await page.waitForURL((url) => url.pathname === "/login" && url.searchParams.get("next") === "/dashboard");
  const unconfigured = await isAuthUnconfigured(page);
  if (unconfigured) assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).isVisible(), true);
  else assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).count(), 0);
  await page.goto(`${baseUrl}/auth/callback?next=https://other.example&code=invalid`);
  await page.waitForURL(unconfigured ? "**/login?state=unavailable" : "**/login?state=oauth-error");
  assert.equal(new URL(page.url()).origin, new URL(baseUrl).origin);
  await page.close();
});
