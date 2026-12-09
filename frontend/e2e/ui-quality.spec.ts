/**
 * Cross-cutting UI quality checks, run in a real browser against the running stack: responsive layout at the
 * five reference widths, the mobile navigation drawer, keyboard access and visible focus, reduced motion, and
 * the rule that the application loads nothing from outside its own origin and trips no CSP violation.
 */
import { expect, test, type Page } from "@playwright/test";

import type { TraceDetail } from "../src/features/admin/contracts";

test.use({ actionTimeout: 30_000, navigationTimeout: 30_000 });

const KEY = "employee-it-support";
const widths = [1440, 1280, 1024, 768, 390] as const;

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

async function signIn(page: Page) {
  await page.goto("/admin");
  await page.getByLabel("Username").fill(required("E2E_ADMIN_USERNAME"));
  await page.getByLabel("Password").fill(required("E2E_ADMIN_PASSWORD"));
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
}

const overflow = (page: Page) => page.evaluate<number>("document.documentElement.scrollWidth - window.innerWidth");

/** An execution to open: ask one real synthetic question and wait for its stored trace. */
async function aTraceId(page: Page): Promise<string> {
  const asked = await page.request.post("/api/v1/assistant/messages", { data: { message: "Where can I get IT help?" }, timeout: 180_000 });
  expect(asked.status()).toBe(200);
  const traceId = ((await asked.json()) as { trace_id: string }).trace_id;
  await expect.poll(async () => {
    const response = await page.request.get(`/api/v1/admin/traces/${traceId}`);
    if (response.status() !== 200) return response.status();
    return ((await response.json()) as TraceDetail).summary.complete ? "complete" : "partial";
  }, { timeout: 60_000 }).toBe("complete");
  return traceId;
}

/**
 * A configuration revision that is not the active one, so the comparison table is on screen. A fresh install has a
 * single revision; saving identical settings creates a second without changing behaviour.
 */
async function historicalConfiguration(page: Page, baseURL: string): Promise<number> {
  const response = await page.request.get("/api/v1/admin/runtime-config/versions");
  expect(response.status()).toBe(200);
  const history = (await response.json()) as { version: number; is_active: boolean; settings: object }[];
  const inactive = history.find(({ is_active }) => !is_active);
  if (inactive) return inactive.version;
  const active = history.find(({ is_active }) => is_active);
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value;
  if (!active || !csrf) throw new Error("No active configuration or CSRF cookie.");
  const saved = await page.request.post("/api/v1/admin/runtime-config", {
    headers: { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf },
    data: { settings: active.settings, change_note: "Synthetic layout check: identical settings.", expected_version: active.version },
  });
  expect(saved.status()).toBe(201);
  return active.version;
}

test("every screen fits the page at 1440, 1280, 1024, 768 and 390 px, and loads nothing from another origin", async ({ page, baseURL }) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  const origin = new URL(baseURL).origin;
  const foreign = new Set<string>();
  const violations: string[] = [];
  page.on("request", (request) => {
    const url = request.url();
    if (!url.startsWith(origin) && !url.startsWith("data:")) foreign.add(new URL(url).origin);
  });
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy/i.test(message.text())) violations.push(message.text().slice(0, 120));
  });
  page.on("pageerror", (error) => violations.push(`pageerror: ${error.name}`));

  await signIn(page);
  const traceId = await aTraceId(page);
  const historical = await historicalConfiguration(page, baseURL);
  const routes = [
    "/", "/admin/prompts", `/admin/prompts/${KEY}`, "/admin/playground", "/admin/configuration",
    `/admin/configuration?version=${historical}`, "/admin/traces", `/admin/traces/${traceId}`, "/admin/audit", "/admin/users",
  ];
  const tooWide: string[] = [];
  for (const width of widths) {
    await page.setViewportSize({ width, height: width >= 1024 ? 800 : 900 });
    for (const route of routes) {
      await page.goto(route);
      await page.waitForLoadState("networkidle");
      await expect(page.locator("h1").first()).toBeVisible();
      const extra = await overflow(page);
      if (extra > 1) tooWide.push(`${route} @${width}: ${extra}px`);
    }
  }
  expect(tooWide, "pages wider than the viewport").toEqual([]);
  expect([...foreign], "requests to another origin").toEqual([]);
  expect(violations, "CSP violations or script errors").toEqual([]);
});

test("on a narrow screen the navigation is a drawer that traps focus, closes with Escape and returns focus", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page);
  await expect(page.getByRole("navigation", { name: "Workspace sections" })).toBeHidden();
  const opener = page.getByRole("button", { name: "Open menu" });
  await opener.click();
  const drawer = page.getByRole("dialog", { name: "Workspace menu" });
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole("button", { name: "Close menu" })).toBeFocused();
  // The page behind the drawer is inert, so Tab cannot reach it.
  await expect(page.locator("#workspace")).not.toBeFocused();
  for (let step = 0; step < 12; step += 1) {
    await page.keyboard.press("Tab");
    expect(await page.evaluate<boolean>("document.querySelector('[role=dialog]').contains(document.activeElement)")).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(drawer).toHaveCount(0);
  await expect(opener).toBeFocused();
  await opener.click();
  await drawer.getByRole("link", { name: "Traces" }).click();
  await expect(page).toHaveURL(/\/admin\/traces$/);
  await expect(page.getByRole("heading", { name: "Traces", exact: true })).toBeVisible();
});

test("the keyboard reaches a skip link first, focus is always visible, and reduced motion is honoured", async ({ page }) => {
  await signIn(page);
  await page.goto("/admin/prompts");
  // The shell appears once the session check returns; start tabbing only then.
  await expect(page.getByRole("heading", { name: "Prompts", exact: true })).toBeVisible();
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toBeFocused();
  const box = await skip.boundingBox();
  expect(box && box.x >= 0 && box.y >= 0 && box.width > 0).toBe(true);
  await page.keyboard.press("Enter");
  await expect(page.locator("#workspace")).toBeFocused();

  // Every kind of control shows a focus indicator (an outline or a ring).
  const indicators = ["a[href='/admin/traces']", "button:has-text('Sign out')", "main a[href^='/admin/prompts/']"];
  for (const selector of indicators) {
    await page.locator(selector).first().focus();
    const visible = await page.evaluate<boolean>(
      "(() => { const s = getComputedStyle(document.activeElement); return (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none'; })()");
    expect(visible, `focus indicator on ${selector}`).toBe(true);
  }

  const duration = () => page.evaluate<number>(
    "parseFloat(getComputedStyle(document.querySelector('button')).transitionDuration) * (getComputedStyle(document.querySelector('button')).transitionDuration.endsWith('ms') ? 0.001 : 1)");
  await page.emulateMedia({ reducedMotion: "no-preference" });
  expect(await duration()).toBeGreaterThanOrEqual(0.12);
  expect(await duration()).toBeLessThanOrEqual(0.2);
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(await duration()).toBeLessThan(0.001);
});

test("the employee assistant is usable at 390 px with the keyboard alone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "How can we help?" })).toBeVisible();
  // The synthetic-demo status and the credential warning stay visible on a narrow screen.
  await expect(page.getByText("Synthetic demo", { exact: true })).toBeVisible();
  await expect(page.getByText(/Never type passwords or one-time codes/)).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(1);
  const first = page.getByRole("group", { name: "Common issues" }).getByRole("button").first();
  await first.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("group", { name: "Reply options" }).getByRole("button").first()).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("guided-message").last()).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(1);
});
