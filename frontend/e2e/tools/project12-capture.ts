/**
 * Captures genuine screenshots of a running disposable stack for the Project 12 before/after
 * comparison. It drives the real UI and never intercepts or stubs a response.
 *
 *   node e2e/tools/project12-capture.ts <before|after> <output-dir>
 *
 * Environment: DEMO_ENV (path to the git-ignored `demo-env.json` written by
 * `scripts.demo_environment`), CAPTURE_WIDTHS (default "1440"). Credentials are read from that
 * file and are never printed or written anywhere else.
 */
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium, request, type BrowserContext, type Page } from "@playwright/test";

type Role = "ADMIN" | "ANALYST" | "ANON";
interface Screen { name: string; role: Role; route: string; ready: (page: Page) => Promise<void>; fullPage?: boolean }

const heights: Record<string, number> = { "1440": 900, "1280": 800, "390": 844 };

const heading = (page: Page, name: string | RegExp) =>
  page.getByRole("heading", { name }).first().waitFor({ timeout: 30_000 });

const screens: Record<string, readonly Screen[]> = {
  before: [
    { name: "01-entry-root", role: "ANON", route: "/", ready: (page) => heading(page, /How can we help/i) },
    { name: "02-admin-sign-in", role: "ANON", route: "/admin", ready: (page) => heading(page, "Sign in") },
    { name: "03-admin-landing", role: "ADMIN", route: "/admin", ready: (page) => heading(page, "Prompts") },
    { name: "04-prompt-detail", role: "ADMIN", route: "/admin/prompts/employee-it-support", ready: (page) => page.getByRole("button", { name: /^Version 1/ }).first().waitFor() },
    { name: "05-playground", role: "ADMIN", route: "/admin/playground", ready: (page) => heading(page, "Playground") },
    { name: "06-configuration", role: "ADMIN", route: "/admin/configuration", ready: (page) => heading(page, "Configuration") },
    { name: "07-traces", role: "ANALYST", route: "/admin/traces", ready: (page) => heading(page, "Traces") },
    { name: "08-audit", role: "ADMIN", route: "/admin/audit", ready: (page) => heading(page, "Audit history") },
    { name: "09-users", role: "ADMIN", route: "/admin/users", ready: (page) => heading(page, "User access") },
  ],
  after: [
    { name: "01-entry-root", role: "ANON", route: "/", ready: (page) => heading(page, "Sign in") },
    { name: "02-admin-sign-in", role: "ANON", route: "/admin", ready: (page) => heading(page, "Sign in") },
    { name: "03-admin-landing", role: "ADMIN", route: "/admin", ready: (page) => heading(page, "Overview") },
    { name: "04-prompt-detail", role: "ADMIN", route: "/admin/prompts/business-policy-assistant", ready: (page) => page.getByRole("button", { name: /^Version 1/ }).first().waitFor() },
    { name: "05-playground", role: "ADMIN", route: "/admin/playground", ready: (page) => heading(page, "Playground") },
    { name: "06-configuration", role: "ADMIN", route: "/admin/configuration", ready: (page) => heading(page, "Runtime Configuration") },
    { name: "07-traces", role: "ANALYST", route: "/admin/traces", ready: (page) => heading(page, "Observability") },
    { name: "08-audit", role: "ADMIN", route: "/admin/audit", ready: (page) => heading(page, "Change History") },
    { name: "09-users", role: "ADMIN", route: "/admin/users", ready: (page) => heading(page, "Access Management") },
    { name: "10-reference-application", role: "ANON", route: "/reference", ready: (page) => heading(page, "Policy Assistant") },
    { name: "11-analyst-landing", role: "ANALYST", route: "/admin", ready: (page) => heading(page, "Overview"), fullPage: false },
  ],
};

async function main(): Promise<void> {
  const [label, output] = process.argv.slice(2);
  const plan = label ? screens[label] : undefined;
  if (!label || !plan || !output) throw new Error("Usage: project12-capture.ts <before|after> <output-dir>");
  const demoEnv = process.env.DEMO_ENV;
  if (!demoEnv) throw new Error("Set DEMO_ENV.");
  const values = JSON.parse(await readFile(demoEnv, "utf8")) as Record<string, string>;
  const base = values.REGRESSION_WEB_URL;
  if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw new Error("DEMO_ENV must name a loopback web URL.");

  const states = new Map<Role, Awaited<ReturnType<Awaited<ReturnType<typeof request.newContext>>["storageState"]>>>();
  for (const role of ["ADMIN", "ANALYST"] as const) {
    const api = await request.newContext({ baseURL: base, extraHTTPHeaders: { Origin: base } });
    const login = await api.post("/api/v1/auth/login", {
      data: { username: values[`E2E_${role}_USERNAME`], password: values[`E2E_${role}_PASSWORD`] },
    });
    if (login.status() !== 200) throw new Error(`Sign-in for ${role} failed with HTTP ${login.status()}.`);
    states.set(role, await api.storageState());
    await api.dispose();
  }

  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const failures: string[] = [];
  const results: { screen: string; width: number; overflowPx: number; consoleErrors: string[] }[] = [];
  for (const width of (process.env.CAPTURE_WIDTHS ?? "1440").split(",").map((value) => value.trim())) {
    const height = heights[width];
    if (height === undefined) throw new Error(`Unsupported width ${width}.`);
    const dir = path.join(output, label, width);
    await mkdir(dir, { recursive: true });
    const contexts = new Map<Role, BrowserContext>();
    for (const screen of plan) {
      let context = contexts.get(screen.role);
      if (!context) {
        const storageState = states.get(screen.role);
        context = await browser.newContext({ baseURL: base, viewport: { width: Number(width), height }, ...(storageState ? { storageState } : {}) });
        contexts.set(screen.role, context);
      }
      const page = await context.newPage();
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(`pageerror: ${error.name}`));
      page.on("console", (message) => { if (message.type() === "error") errors.push(`console: ${message.text().slice(0, 160)}`); });
      try {
        await page.goto(screen.route);
        await screen.ready(page);
        await page.waitForLoadState("networkidle");
        await page.evaluate("window.scrollTo(0, 0)");
        await page.waitForTimeout(250);
        const metrics = await page.evaluate<{ scrollWidth: number; innerWidth: number }>(
          "({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth })");
        results.push({ screen: screen.name, width: Number(width), overflowPx: Math.max(0, metrics.scrollWidth - metrics.innerWidth), consoleErrors: errors });
        await page.screenshot({ path: path.join(dir, `${screen.name}.png`), fullPage: screen.fullPage ?? true });
      } catch (failure) {
        failures.push(`${width}/${screen.name}: ${failure instanceof Error ? failure.message.split("\n")[0] : "failed"}`);
      } finally {
        await page.close();
      }
    }
    for (const context of contexts.values()) await context.close();
  }
  await browser.close();
  await writeFile(path.join(output, label, "metrics.json"), `${JSON.stringify({ label, base, results, failures }, null, 2)}\n`, { flag: "wx" });
  console.log(`Captured ${results.length} screens; ${failures.length} failures.`);
  for (const failure of failures) console.log(`  FAILED ${failure}`);
}

await main();
