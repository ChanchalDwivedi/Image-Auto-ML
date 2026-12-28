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

async function newTestPage(options) {
  const page = await browser.newPage(options);
  await page.addInitScript(() => {
    let serial = 0;
    const widgets = new Map();
    window.turnstile = {
      render(_container, callbacks) {
        const id = `test-widget-${++serial}`;
        widgets.set(id, callbacks);
        callbacks.callback(`test-turnstile-token-${serial}`);
        return id;
      },
      reset(id) { widgets.get(id)?.callback(`test-turnstile-token-${++serial}`); },
      remove(id) { widgets.delete(id); },
    };
    window.testTurnstile = {
      expire() {
        for (const callbacks of widgets.values()) callbacks["expired-callback"]();
      },
    };
  });
  return page;
}

async function waitForCaptcha(page, buttonName) {
  await page.getByRole("button", { name: buttonName }).waitFor({ state: "visible" });
  await page.waitForFunction((name) => {
    const button = [...document.querySelectorAll("button")].find((item) => item.textContent?.trim() === name);
    return button && !button.disabled;
  }, buttonName, { timeout: 5000 });
}

async function blockAndCaptureAuth(page, paths) {
  const bodies = new Map();
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.startsWith("/auth/v1/") && paths.includes(url.pathname)) {
      bodies.set(url.pathname, route.request().postDataJSON());
      await route.abort();
      return;
    }
    await route.continue();
  });
  return bodies;
}

test("auth routes render configured or honest unconfigured states and recovery errors", async () => {
  const page = await newTestPage();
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
  await page.getByRole("heading", { name: "Verify your email" }).waitFor({ state: "visible" });
  assert.equal(await page.getByText("Email verified successfully!", { exact: true }).count(), 0);
  assert.equal(await page.getByRole("button", { name: "Resend verification code" }).count(), 1);
  await page.close();
});

test("registration fields, independent eyes, strength and consent remain accessible", async () => {
  const page = await newTestPage({ viewport: { width: 320, height: 740 } });
  await page.goto(`${baseUrl}/register`);
  assert.equal(await page.locator(".auth-card").isVisible(), true);
  const unconfigured = await isAuthUnconfigured(page);
  if (!unconfigured) await waitForCaptcha(page, "Create account");
  assert.equal(await page.getByRole("button", { name: "Create account" }).isDisabled(), unconfigured);
  const googleButton = page.getByRole("button", { name: "Sign up with Google" });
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
  const page = await newTestPage();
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

test("login forwards one CAPTCHA token and expired challenges disable submission", async () => {
  const page = await newTestPage();
  await page.goto(`${baseUrl}/login`);
  const login = page.getByRole("button", { name: "Log in" });
  const unconfigured = await isAuthUnconfigured(page);
  if (unconfigured) {
    assert.equal(await login.isDisabled(), true);
    await page.close();
    return;
  }
  await page.waitForFunction(() => !!window.turnstile);
  await page.getByLabel("Email", { exact: true }).fill("synthetic@example.org");
  await page.getByLabel("Password", { exact: true }).fill("synthetic-password");
  let submitted;
  await page.route("**/api/auth/login", async (route) => {
    submitted = route.request().postDataJSON();
    await route.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ detail: "Unable to sign in" }) });
  });
  await login.click();
  await page.getByText("We couldn’t sign you in with those details.", { exact: false }).waitFor();
  assert.match(submitted?.captchaToken ?? "", /^test-turnstile-token-/);
  await page.evaluate(() => window.testTurnstile.expire());
  assert.equal(await login.isDisabled(), true);
  await page.close();
});

test("signup and password recovery forward CAPTCHA tokens to Supabase", async () => {
  const page = await newTestPage();
  await page.goto(`${baseUrl}/register`);
  if (await isAuthUnconfigured(page)) { await page.close(); return; }
  await waitForCaptcha(page, "Create account");
  await page.getByLabel("Full name").fill("Synthetic Test");
  await page.getByLabel("Email", { exact: true }).fill("synthetic@example.org");
  await page.getByLabel("Password", { exact: true }).fill("synthetic-password-123");
  await page.getByLabel("Confirm password", { exact: true }).fill("synthetic-password-123");
  await page.getByLabel(/I acknowledge the Terms draft/).check();
  const bodies = await blockAndCaptureAuth(page, ["/auth/v1/signup", "/auth/v1/recover"]);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByText("Registration could not be started.", { exact: false }).waitFor();
  const signupBody = bodies.get("/auth/v1/signup");
  assert.match(signupBody?.gotrue_meta_security?.captcha_token ?? signupBody?.captcha_token ?? "", /^test-turnstile-token-/);

  await page.goto(`${baseUrl}/forgot-password`);
  await waitForCaptcha(page, "Request reset link");
  await page.getByLabel("Email", { exact: true }).fill("synthetic@example.org");
  await page.getByRole("button", { name: "Request reset link" }).click();
  await page.getByText("The request could not be completed.", { exact: false }).waitFor();
  const recoveryBody = bodies.get("/auth/v1/recover");
  assert.match(recoveryBody?.gotrue_meta_security?.captcha_token ?? recoveryBody?.captcha_token ?? "", /^test-turnstile-token-/);
  await page.close();
});

test("verification resend forwards its CAPTCHA token without a live Auth request", async () => {
  const page = await newTestPage();
  await page.addInitScript(() => sessionStorage.setItem("image-automl-pending-email", "synthetic@example.org"));
  await page.goto(`${baseUrl}/verify-email?state=invalid`);
  if (await isAuthUnconfigured(page)) { await page.close(); return; }
  await waitForCaptcha(page, "Resend verification code");
  const bodies = await blockAndCaptureAuth(page, ["/auth/v1/resend"]);
  await page.getByRole("button", { name: "Resend verification code" }).click();
  await page.getByText("A new link could not be confirmed.", { exact: false }).waitFor();
  const resendBody = bodies.get("/auth/v1/resend");
  assert.match(resendBody?.gotrue_meta_security?.captcha_token ?? resendBody?.captcha_token ?? "", /^test-turnstile-token-/);
  await page.close();
});
