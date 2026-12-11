/**
 * Captures genuine screenshots of the running portal at several widths, for before/after review.
 * It drives the real UI against a disposable stack seeded by `ui-seed.ts`; it never intercepts or
 * stubs a response. Each screen also records horizontal page overflow and console errors.
 *
 *   node e2e/tools/ui-capture.ts <label>        # e.g. "before" or "after"
 *
 * Environment: E2E_BASE_URL, UI_FIXTURES, UI_CAPTURE_DIR, E2E_{ADMIN,MANAGER,ANALYST,AUDITOR,NOACCESS}_{USERNAME,PASSWORD},
 * UI_WIDTHS (comma separated, default "1440,390"), UI_CAPTURE_DRILL=1 (also run the real timeout drill).
 */
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium, request, type Browser, type BrowserContext, type Page } from "@playwright/test";

import type { RuntimeVersion } from "../../src/features/admin/contracts";

type Role = "ADMIN" | "MANAGER" | "ANALYST" | "AUDITOR" | "NOACCESS";
interface Fixtures {
  originalConfiguration: number; faultyConfiguration: number; restoredConfiguration: number;
  activePrompt: number; draftPrompt: number;
  traces: { success: string; playground: string; failed: string; recovered: string };
}

const KEY = "business-policy-assistant";
const heights: Record<string, number> = { "1440": 900, "1280": 800, "1024": 768, "768": 1024, "390": 844 };

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name}.`);
  return value;
}

async function session(base: string, role: Role) {
  const origin = new URL(base).origin;
  const api = await request.newContext({ baseURL: base, extraHTTPHeaders: { Origin: origin } });
  const login = await api.post("/api/v1/auth/login", {
    data: { username: required(`E2E_${role}_USERNAME`), password: required(`E2E_${role}_PASSWORD`) },
  });
  if (login.status() !== 200) throw new Error(`Sign-in for ${role} failed with HTTP ${login.status()}.`);
  const state = await api.storageState();
  const csrf = state.cookies.find(({ name }) => name === "aiops_csrf")?.value ?? "";
  return { api, state, headers: { Origin: origin, "X-CSRF-Token": csrf } };
}

interface Result { screen: string; width: number; overflowPx: number; consoleErrors: string[] }

async function main(): Promise<void> {
  const label = process.argv[2];
  if (!label) throw new Error("Pass a label such as before or after.");
  const base = required("E2E_BASE_URL");
  const outRoot = path.join(required("UI_CAPTURE_DIR"), label);
  const fixtures = JSON.parse(await readFile(required("UI_FIXTURES"), "utf8")) as Fixtures;
  const widths = (process.env.UI_WIDTHS ?? "1440,390").split(",").map((value) => value.trim());
  const roles: Role[] = ["ADMIN", "MANAGER", "ANALYST", "AUDITOR", "NOACCESS"];
  const sessions = Object.fromEntries(await Promise.all(roles.map(async (role) => [role, await session(base, role)] as const)));
  const browser: Browser = await chromium.launch({ channel: "msedge", headless: true });
  const results: Result[] = [];
  const failures: string[] = [];

  for (const width of widths) {
    const height = heights[width];
    if (height === undefined) throw new Error(`Unsupported width ${width}.`);
    const dir = path.join(outRoot, width);
    await mkdir(dir, { recursive: true });
    const contexts = new Map<Role | "ANON", BrowserContext>();
    const context = async (role: Role | "ANON"): Promise<BrowserContext> => {
      const existing = contexts.get(role);
      if (existing) return existing;
      const created = await browser.newContext({
        baseURL: base, viewport: { width: Number(width), height },
        ...(role === "ANON" ? {} : { storageState: sessions[role]?.state }),
      });
      contexts.set(role, created);
      return created;
    };

    async function shot(screen: string, role: Role | "ANON", route: string,
      prepare: (page: Page) => Promise<void>, fullPage = true): Promise<void> {
      const page = await (await context(role)).newPage();
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(`pageerror: ${error.name}`));
      page.on("console", (message) => {
        if (message.type() === "error") errors.push(`console: ${message.text().slice(0, 160)}`);
      });
      try {
        await page.goto(route);
        await prepare(page);
        await page.waitForLoadState("networkidle");
        // Sticky headers are drawn where the page happens to be scrolled; start every capture from the top.
        await page.evaluate("window.scrollTo(0, 0)");
        await page.waitForTimeout(250);
        const metrics = await page.evaluate<{ scrollWidth: number; innerWidth: number }>(
          "({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth })");
        results.push({ screen, width: Number(width), overflowPx: Math.max(0, metrics.scrollWidth - metrics.innerWidth), consoleErrors: errors });
        await page.screenshot({ path: path.join(dir, `${screen}.png`), fullPage });
      } catch (failure) {
        failures.push(`${width}/${screen}: ${failure instanceof Error ? failure.message.split("\n")[0] : "failed"}`);
      } finally {
        await page.close();
      }
    }

    const heading = (page: Page, name: string | RegExp) => page.getByRole("heading", { name }).first().waitFor({ timeout: 30_000 });

    await shot("01-assistant-welcome", "ANON", "/", async (page) => { await heading(page, /Ask about the travel and expense policy/i); });
    await shot("02-assistant-reply", "ANON", "/", async (page) => {
      await page.getByLabel("Your question").fill("What is the hotel limit per night?");
      await page.getByRole("button", { name: "Send" }).click();
      await page.getByTestId("ai-message").waitFor({ timeout: 240_000 });
    });
    await shot("03-admin-sign-in", "ANON", "/admin", async (page) => { await heading(page, "Sign in"); });
    await shot("04-prompts-list", "ADMIN", "/admin/prompts", async (page) => { await heading(page, "Prompt Management"); await page.getByRole("table").waitFor(); });
    await shot("05-prompt-active", "ADMIN", `/admin/prompts/${KEY}`, async (page) => {
      await page.getByRole("button", { name: /^Version 1/ }).waitFor();
    });
    await shot("06-prompt-draft-selected", "ADMIN", `/admin/prompts/${KEY}?version=${fixtures.draftPrompt}`, async (page) => {
      await page.getByRole("button", { name: /^Version 2/ }).waitFor();
    });
    await shot("07-prompt-compare", "ADMIN", `/admin/prompts/${KEY}?version=${fixtures.draftPrompt}`, async (page) => {
      await page.getByRole("button", { name: "Compare versions" }).click();
      await heading(page, "Compare versions");
    });
    await shot("08-playground-empty", "ADMIN", "/admin/playground", async (page) => { await heading(page, "Playground"); });
    await shot("09-playground-result", "MANAGER", `/admin/playground?prompt=${KEY}&version=${fixtures.draftPrompt}`, async (page) => {
      await heading(page, "Playground");
      await page.getByLabel("Prompt", { exact: true }).selectOption(KEY);
      await page.getByLabel("Prompt version").selectOption(String(fixtures.draftPrompt));
      await page.getByLabel("Test message").fill("What is the hotel limit per night?");
      await page.getByRole("button", { name: "Run test" }).click();
      await page.getByRole("heading", { name: "Model reply" }).waitFor({ timeout: 240_000 });
    });
    await shot("10-configuration-active", "ADMIN", "/admin/configuration", async (page) => { await heading(page, "Runtime Configuration"); await page.getByRole("button", { name: /^Version 1/ }).waitFor(); });
    await shot("11-configuration-historical-faulty", "ADMIN", `/admin/configuration?version=${fixtures.faultyConfiguration}`, async (page) => {
      await page.getByRole("button", { name: `Version ${fixtures.faultyConfiguration}`, exact: true }).waitFor();
    });
    await shot("12-configuration-restore-dialog", "ADMIN", `/admin/configuration?version=${fixtures.faultyConfiguration}`, async (page) => {
      await page.getByRole("button", { name: "Restore settings" }).click();
      await page.getByRole("dialog").waitFor();
    }, false);
    await shot("13-configuration-edit-dialog", "ADMIN", "/admin/configuration", async (page) => {
      await page.getByRole("button", { name: "Edit settings" }).click();
      await page.getByRole("dialog").getByLabel("Local model").waitFor();
    }, false);
    await shot("14-traces-default", "ANALYST", "/admin/traces", async (page) => { await heading(page, "Observability"); });
    await shot("15-traces-failed-filter", "ANALYST", "/admin/traces?range=24h&outcome=failed", async (page) => {
      await page.getByRole("table").waitFor({ timeout: 30_000 });
    });
    await shot("16-trace-failed", "ANALYST", `/admin/traces/${fixtures.traces.failed}`, async (page) => {
      await heading(page, "Failed execution");
      await page.getByRole("list", { name: "Operations in this trace" }).waitFor();
    });
    await shot("17-trace-success", "ANALYST", `/admin/traces/${fixtures.traces.recovered}`, async (page) => {
      await heading(page, "Successful execution");
    });
    await shot("18-audit-list", "AUDITOR", "/admin/audit", async (page) => { await heading(page, "Change History"); await page.getByRole("table").waitFor(); });
    await shot("19-audit-restore-details", "AUDITOR", "/admin/audit", async (page) => {
      await page.getByLabel("Action", { exact: true }).selectOption("config.restored");
      await page.getByRole("button", { name: "Apply filters" }).click();
      await page.getByRole("button", { name: "View details" }).first().click();
      await page.getByRole("region", { name: "Event details" }).waitFor();
    });
    await shot("20-user-access", "ADMIN", "/admin/users", async (page) => { await heading(page, "Access Management"); await page.getByRole("table").waitFor(); });
    await shot("21-role-manager-landing", "MANAGER", "/admin", async (page) => { await heading(page, "Overview"); }, false);
    await shot("22-role-analyst-landing", "ANALYST", "/admin", async (page) => { await heading(page, /./); }, false);
    await shot("23-role-auditor-landing", "AUDITOR", "/admin", async (page) => { await heading(page, /./); }, false);
    await shot("24-role-noaccess-landing", "NOACCESS", "/admin", async (page) => { await heading(page, /./); }, false);

    if (process.env.UI_CAPTURE_DRILL === "1") {
      const admin = sessions.ADMIN;
      if (!admin) throw new Error("Missing administrator session.");
      const current = (await (await admin.api.get("/api/v1/admin/runtime-config")).json()) as RuntimeVersion;
      const saved = await admin.api.post("/api/v1/admin/runtime-config", {
        headers: admin.headers, data: {
          settings: { ...current.settings, timeout_seconds: 1, max_output_tokens: 1024 },
          change_note: "Synthetic recovery drill: set a one-second model timeout.", expected_version: current.version,
        },
      });
      if (saved.status() !== 201) throw new Error("The drill configuration could not be saved.");
      const faulty = (await saved.json()) as RuntimeVersion;
      try {
        await shot("25-assistant-error", "ANON", "/", async (page) => {
          await page.getByLabel("Your question").fill("Explain every hotel, meal and taxi rule in detail, step by step.");
          await page.getByRole("button", { name: "Send" }).click();
          await page.getByTestId("error-trace-id").waitFor({ state: "attached", timeout: 120_000 });
        });
      } finally {
        const restore = await admin.api.post(`/api/v1/admin/runtime-config/versions/${current.version}/restore`, {
          headers: admin.headers, data: {
            change_note: "Synthetic recovery drill: restore the last working settings.", expected_version: faulty.version,
          },
        });
        if (restore.status() !== 201) {
          failures.push(`${width}/drill: the working configuration could not be restored; restore it manually.`);
        }
      }
    }
    for (const created of contexts.values()) await created.close();
  }

  await browser.close();
  for (const created of Object.values(sessions)) await created.api.dispose();
  await mkdir(outRoot, { recursive: true });
  await writeFile(path.join(outRoot, "metrics.json"), `${JSON.stringify({ label, widths, results, failures }, null, 2)}\n`, { flag: "wx" });
  console.log(`Captured ${results.length} screens; ${failures.length} failures.`);
  for (const failure of failures) console.log(`  FAILED ${failure}`);
}

await main();
