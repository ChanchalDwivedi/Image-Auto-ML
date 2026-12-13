import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { chromium } from "@playwright/test";

const baseUrl = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
let browser;

function containsSubmittedValue(url, sampleValues) {
  const queryValues = [...url.searchParams.values()];
  return sampleValues.some((value) => queryValues.some((queryValue) => queryValue.includes(value)));
}

function watchUnexpectedRequests(page, sampleValues) {
  const unexpected = [];
  const expectedOrigin = new URL(baseUrl).origin;
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (request.method() !== "GET" || url.origin !== expectedOrigin || url.pathname.startsWith("/api/") || containsSubmittedValue(url, sampleValues)) {
      unexpected.push(`${request.method()} ${request.url()}`);
    }
  });
  return unexpected;
}

test.before(async () => {
  browser = await chromium.launch({ channel: "chrome", headless: true });
});

test("request watcher recognizes plus-encoded form values", () => {
  assert.equal(containsSubmittedValue(new URL("http://localhost/?class=Healthy+leaf"), ["Healthy leaf"]), true);
});

test.after(async () => {
  await browser?.close();
});

test("public routes render their actual headings", async () => {
  const page = await browser.newPage();
  const routes = [
    ["/", "From a few descriptions to an image classifier."],
    ["/about", "About Image AutoML"],
    ["/contact", "Contact"],
    ["/docs", "Documentation status"],
    ["/privacy", "Privacy draft"],
    ["/terms", "Terms draft"],
    ["/cookies", "Cookies draft"],
  ];
  for (const [route, heading] of routes) {
    const response = await page.goto(`${baseUrl}${route}`);
    assert.equal(response?.status(), 200, route);
    assert.equal(await page.locator("h1").innerText(), heading, route);
  }
  await page.close();
});

test("navigation, theme, and guest demo work without a backend", async () => {
  const page = await browser.newPage();
  await page.goto(baseUrl);
  await page.getByRole("link", { name: "Features", exact: true }).first().click();
  await page.waitForURL("**/#features");
  assert.equal(new URL(page.url()).hash, "#features");

  const theme = page.getByLabel("Color theme");
  await theme.selectOption("dark");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.reload();
  await page.waitForFunction(() => document.querySelector('select[aria-label="Color theme"]')?.value === "dark");
  assert.equal(await page.getByLabel("Color theme").inputValue(), "dark");
  await theme.selectOption("light");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "light");
  await theme.selectOption("system");
  await theme.focus();
  assert.equal(await theme.evaluate((select) => getComputedStyle(select.parentElement).outlineStyle), "solid");

  const unexpected = watchUnexpectedRequests(page, ["Leaf classifier", "Healthy leaf", "Diseased leaf", "A green leaf with no visible spots", "A leaf with visible dark spots"]);

  await page.getByRole("button", { name: /Preview selections/ }).click();
  assert.match(await page.locator(".form-errors").innerText(), /Project name must/);
  await page.getByLabel("Project name").fill("Leaf classifier");
  const classes = page.locator(".class-entry");
  await classes.nth(0).getByLabel("Class name").fill("Healthy leaf");
  await classes.nth(0).getByLabel("Visual description").fill("A green leaf with no visible spots");
  await classes.nth(1).getByLabel("Class name").fill("Diseased leaf");
  await classes.nth(1).getByLabel("Visual description").fill("A leaf with visible dark spots");
  await page.getByRole("checkbox", { name: "ResNet50" }).check();
  await page.getByRole("button", { name: /Preview selections/ }).click();
  assert.match(await page.locator(".preview-result").innerText(), /Local preview only/);
  assert.match(await page.locator(".preview-result").innerText(), /No data was sent or saved/);
  await page.getByRole("button", { name: /Register to train later/ }).click();
  assert.match(await page.getByRole("status").last().innerText(), /Registration is not connected yet/);
  await page.getByRole("button", { name: "Reset" }).click();
  assert.equal(await page.getByLabel("Project name").inputValue(), "");
  assert.match(await page.locator(".preview-result").innerText(), /Empty preview/);
  assert.deepEqual(unexpected, [], "guest demo sent no data-bearing or cross-origin request");

  await page.getByRole("button", { name: "Play preview video" }).click();
  assert.match(await page.getByRole("status").last().innerText(), /video is not available yet/);
  await page.getByRole("button", { name: "Login", exact: true }).first().click();
  assert.match(await page.getByRole("status").first().innerText(), /Login is not available yet/);

  const screenshotDir = path.resolve("test-results");
  await mkdir(screenshotDir, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    window.scrollTo(0, 0);
  });
  await page.waitForFunction(() => scrollY === 0);
  await page.screenshot({ path: path.join(screenshotDir, "home-desktop.png"), fullPage: true, animations: "disabled" });
  await page.close();
});

test("contact validates locally and never claims delivery", async () => {
  const page = await browser.newPage();
  await page.goto(`${baseUrl}/contact`);
  const unexpected = watchUnexpectedRequests(page, ["Ada", "ada@example.org", "Question", "A complete message for review."]);
  await page.getByRole("button", { name: "Check message" }).click();
  assert.match(await page.locator(".form-errors").innerText(), /valid email address/);
  await page.getByLabel("Name").fill("Ada");
  await page.getByLabel("Email").fill("ada@example.org");
  await page.getByLabel("Subject").fill("Question");
  await page.getByLabel("Message").fill("A complete message for review.");
  await page.getByRole("button", { name: "Check message" }).click();
  assert.match(await page.getByRole("status").innerText(), /Nothing was sent or saved/);
  assert.deepEqual(unexpected, [], "contact check sent no data-bearing or cross-origin request");
  await page.close();
});

test("theme remains usable when browser storage is blocked", async () => {
  const page = await browser.newPage();
  await page.addInitScript(() => {
    Storage.prototype.getItem = () => { throw new DOMException("Blocked", "SecurityError"); };
    Storage.prototype.setItem = () => { throw new DOMException("Blocked", "SecurityError"); };
  });
  await page.goto(baseUrl);
  await page.getByLabel("Color theme").selectOption("dark");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.close();

  const writeOnlyBlocked = await browser.newPage();
  await writeOnlyBlocked.addInitScript(() => {
    const originalSetItem = Storage.prototype.setItem;
    originalSetItem.call(localStorage, "image-automl-theme", "light");
    Storage.prototype.setItem = () => { throw new DOMException("Blocked", "QuotaExceededError"); };
  });
  await writeOnlyBlocked.goto(baseUrl);
  await writeOnlyBlocked.getByLabel("Color theme").selectOption("dark");
  assert.equal(await writeOnlyBlocked.getByLabel("Color theme").inputValue(), "dark");
  assert.equal(await writeOnlyBlocked.locator("html").getAttribute("data-theme"), "dark");
  await writeOnlyBlocked.close();
});

test("skip link reaches main content from the keyboard", async () => {
  const page = await browser.newPage();
  await page.goto(baseUrl);
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").innerText(), "Skip to content");
  await page.keyboard.press("Enter");
  assert.equal(new URL(page.url()).hash, "#main-content");
  await page.close();
});

test("mobile navigation fits and reduced motion is respected", async () => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
  await page.goto(baseUrl);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no horizontal overflow");
  await page.setViewportSize({ width: 320, height: 740 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no horizontal overflow at 320px");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("navigation", { name: "Mobile navigation" }).getByRole("link", { name: "FAQ" }).click();
  await page.waitForURL("**/#faq");
  assert.equal(new URL(page.url()).hash, "#faq");
  assert.equal(await page.getByRole("button", { name: "Open menu" }).getAttribute("aria-expanded"), "false");
  assert.equal(await page.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches), true);
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    window.scrollTo(0, 0);
  });
  await page.waitForFunction(() => scrollY === 0);
  await page.screenshot({ path: path.resolve("test-results", "home-mobile.png"), fullPage: true, animations: "disabled" });
  await page.close();
});
