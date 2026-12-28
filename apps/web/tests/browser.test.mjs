import assert from "node:assert/strict";
import test from "node:test";
import { chromium } from "@playwright/test";

const baseUrl = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
let browser;

test.before(async () => { browser = await chromium.launch({ channel: "chrome", headless: true }); });
test.after(async () => { await browser?.close(); });

test("public routes render current headings and removed routes are unavailable", async () => {
  const page = await browser.newPage();
  for (const [route, heading] of [["/", "CLASVIORA"], ["/contact", "Let's Connect."], ["/privacy", "Privacy Policy"], ["/terms", "Terms of Service"], ["/cookies", "Cookie Policy"]]) {
    const response = await page.goto(`${baseUrl}${route}`);
    assert.equal(response?.status(), 200, route);
    assert.equal(response?.headers()["x-content-type-options"], "nosniff", route);
    assert.equal(response?.headers()["referrer-policy"], "strict-origin-when-cross-origin", route);
    if (route === "/") {
      assert.equal(await page.getByRole("heading", { level: 1, name: heading }).count(), 1, route);
    } else {
      assert.equal(await page.locator("h1").innerText(), heading, route);
    }
  }
  for (const route of ["/about", "/showcase", "/docs"]) {
    const response = await page.goto(`${baseUrl}${route}`);
    assert.equal(response?.status(), 404, route);
  }
  await page.close();
});

test("navigation, theme and video-only sections work without a backend", async () => {
  const page = await browser.newPage();
  await page.goto(baseUrl);
  await page.getByRole("link", { name: "Features", exact: true }).first().click();
  await page.waitForURL("**/#features");
  assert.equal(await page.getByRole("navigation", { name: "Primary navigation" }).getByRole("link", { name: "Projects", exact: true }).getAttribute("href"), "/dashboard");
  assert.equal(await page.getByRole("link", { name: "Get Started", exact: true }).first().getAttribute("href"), "/register");
  const theme = page.getByRole("switch", { name: "Dark mode" });
  await theme.click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === "dark");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.reload();
  await page.waitForFunction(() => document.querySelector('[aria-label="Dark mode"]')?.getAttribute("aria-checked") === "true");
  assert.equal(await page.getByRole("switch", { name: "Dark mode" }).getAttribute("aria-checked"), "true");
  await page.getByRole("switch", { name: "Dark mode" }).click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === "light");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "light");
  assert.equal(await page.locator("#demo").count(), 1);
  if (await page.locator(".remote-demo-empty").count()) {
    assert.equal((await page.locator("#demo").innerText()).trim(), "");
    assert.equal(await page.locator("#demo iframe, #demo video").count(), 0);
  }
  if (await page.locator(".hero-video-fallback").count()) {
    assert.equal((await page.locator(".hero-video-stage").innerText()).trim(), "");
    assert.equal(await page.locator(".hero-video-stage iframe, .hero-video-stage video").count(), 0);
  }
  await page.close();
});

test("contact uses direct functional links without a form", async () => {
  const page = await browser.newPage();
  await page.goto(`${baseUrl}/contact`);
  assert.equal(await page.locator('a[href="mailto:dwivedichanchal1@gmail.com"]').count(), 2);
  assert.equal(await page.locator('a[href="tel:+918691936252"]').count(), 2);
  assert.equal(await page.locator("form").count(), 0);
  await page.close();
});

test("skip link, mobile navigation, overflow and reduced motion work", async () => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
  await page.goto(baseUrl);
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").innerText(), "Skip to content");
  await page.keyboard.press("Enter");
  assert.equal(new URL(page.url()).hash, "#main-content");
  for (const width of [320, 375, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `no overflow at ${width}px`);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open menu" }).click();
  const mobileNav = page.getByRole("navigation", { name: "Mobile navigation" });
  await mobileNav.getByRole("link", { name: "Features", exact: true }).click();
  await page.waitForURL("**/#features");
  assert.equal(await page.getByRole("button", { name: "Open menu" }).getAttribute("aria-expanded"), "false");
  assert.equal(await page.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches), true);
  await page.close();
});
