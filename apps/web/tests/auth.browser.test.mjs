import assert from "node:assert/strict";
import test from "node:test";
import { chromium } from "@playwright/test";

const baseUrl = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
let browser;

test.before(async () => { browser = await chromium.launch({ channel: "chrome", headless: true }); });
test.after(async () => { await browser?.close(); });

test("auth routes render honest unconfigured and recovery states", async () => {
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
  assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).isVisible(), true);
  await page.goto(`${baseUrl}/verify-email?state=invalid`);
  assert.equal(await page.getByText("This verification link is invalid, expired, or already used.", { exact: false }).isVisible(), true);
  await page.close();
});

test("registration fields, independent eyes, strength and consent remain accessible", async () => {
  const page = await browser.newPage({ viewport: { width: 320, height: 740 } });
  await page.goto(`${baseUrl}/register`);
  assert.equal(await page.getByRole("button", { name: "Create account" }).isDisabled(), true);
  assert.equal(await page.getByRole("button", { name: "Continue with Google" }).isDisabled(), true);
  await page.getByLabel("Password", { exact: true }).fill("long enough Passphrase 123!");
  await page.getByLabel("Confirm password", { exact: true }).fill("different passphrase");
  await page.getByRole("button", { name: "Show password", exact: true }).click();
  assert.equal(await page.getByLabel("Password", { exact: true }).getAttribute("type"), "text");
  assert.equal(await page.getByLabel("Confirm password", { exact: true }).getAttribute("type"), "password");
  await page.getByRole("button", { name: "Show confirm password" }).click();
  assert.equal(await page.getByLabel("Confirm password", { exact: true }).getAttribute("type"), "text");
  assert.match(await page.locator(".password-strength").innerText(), /Strong strength estimate/);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.close();
});

test("protected dashboard redirects and callback never follows external next", async () => {
  const page = await browser.newPage();
  await page.goto(`${baseUrl}/dashboard`);
  await page.waitForURL((url) => url.pathname === "/login" && url.searchParams.get("next") === "/dashboard");
  assert.equal(await page.getByText("Authentication is not configured on this site.", { exact: false }).isVisible(), true);
  await page.goto(`${baseUrl}/auth/callback?next=https://other.example&code=invalid`);
  await page.waitForURL("**/login?state=unavailable");
  assert.equal(new URL(page.url()).origin, "http://localhost:3000");
  await page.close();
});
