import { writeFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

import type { PlaygroundResult, RuntimeVersion, TraceDetail, TraceSearchResult } from "../src/features/admin/contracts";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const CONFIG = "/api/v1/admin/runtime-config";
const KEY = "business-policy-assistant";
const MARKER = "trace-browser-marker-2b7e";

interface Accounts { users: { id: string; username: string; bundles: string[] }[] }

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
}

async function current(page: Page): Promise<RuntimeVersion> {
  const response = await page.request.get(CONFIG);
  expect(response.status()).toBe(200);
  return (await response.json()) as RuntimeVersion;
}

/** Export is batched, so poll the explorer API until Jaeger holds every span of the trace. */
async function completeTrace(page: Page, traceId: string): Promise<TraceDetail> {
  const holder: { detail: TraceDetail | null } = { detail: null };
  await expect.poll(async () => {
    const response = await page.request.get(`/api/v1/admin/traces/${traceId}`);
    if (response.status() !== 200) return response.status();
    holder.detail = (await response.json()) as TraceDetail;
    return holder.detail.summary.complete ? "complete" : "partial";
  }, { timeout: 60_000 }).toBe("complete");
  if (!holder.detail) throw new Error(`Trace ${traceId} was not returned.`);
  return holder.detail;
}

test("AC-TRC: an analyst follows a reference ID to the cause of a failure and filters executions", async ({
  page, browser, baseURL,
}) => {
  const admin = required("E2E_ADMIN_USERNAME");
  const adminPassword = required("E2E_ADMIN_PASSWORD");
  const analyst = required("E2E_ANALYST_USERNAME");
  const analystPassword = required("E2E_ANALYST_PASSWORD");
  if (!baseURL) throw new Error("Missing browser base URL.");

  await signIn(page, admin, adminPassword);
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value;
  if (!csrf) throw new Error("Missing CSRF session cookie.");
  const headers = { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf };
  const accounts = (await (await page.request.get("/api/v1/admin/users")).json()) as Accounts;
  const account = accounts.users.find(({ username }) => username === analyst);
  if (!account) throw new Error("The synthetic analyst account is missing.");
  if (!account.bundles.includes("support_analyst")) {
    const granted = await page.request.put(`/api/v1/admin/users/${account.id}/bundles`, {
      headers, data: { bundles: [...account.bundles, "support_analyst"] },
    });
    expect(granted.status()).toBe(200);
  }

  const assistant = await page.context().newPage();
  await assistant.goto("/reference");
  await assistant.getByLabel("Your question").fill(`Can I take a taxi from the airport at night? ${MARKER}`);
  await assistant.getByRole("button", { name: "Send" }).click();
  await expect(assistant.getByTestId("reply-trace-id")).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  const successId = (await assistant.getByTestId("reply-trace-id").textContent()) ?? "";

  const original = await current(page);
  let lowered: RuntimeVersion | null = null;
  let failureId: string | undefined;
  try {
    const save = await page.request.post(CONFIG, {
      headers,
      data: {
        settings: { ...original.settings, timeout_seconds: 1, max_output_tokens: 1024 },
        change_note: "Synthetic trace test: a one-second timeout reproduces a model timeout.",
        expected_version: original.version,
      },
    });
    expect(save.status()).toBe(201);
    lowered = (await save.json()) as RuntimeVersion;
    await assistant.getByLabel("Your question").fill(`Write a detailed, step-by-step guide to every rule in the travel policy. ${MARKER}`);
    await assistant.getByRole("button", { name: "Send" }).click();
    await expect(assistant.getByTestId("error-trace-id")).toHaveText(/^[0-9a-f]{32}$/, { timeout: 60_000 });
    failureId = (await assistant.getByTestId("error-trace-id").textContent()) ?? "";
    await assistant.screenshot({ path: `${OUT}/ac-trc-employee-error.png`, fullPage: true });
  } finally {
    const live = await current(page);
    if (lowered?.id === live.id) {
      const restore = await page.request.post(`${CONFIG}/versions/${original.version}/restore`, {
        headers, data: { change_note: "Restore the settings used before the trace test.", expected_version: live.version },
      });
      expect(restore.status()).toBe(201);
    }
    await assistant.close();
  }
  if (!lowered || !failureId) throw new Error("The timeout configuration was not saved.");

  await page.getByRole("link", { name: /^Playground/ }).click();
  await page.getByLabel("Prompt", { exact: true }).selectOption(KEY);
  await page.getByLabel("Test message").fill(`A colleague needs a diagramming tool installed. What is the process? ${MARKER}`);
  const ran = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/admin/playground") && response.request().method() === "POST", { timeout: 180_000 });
  await page.getByRole("button", { name: "Run test" }).click();
  const run = (await (await ran).json()) as PlaygroundResult;
  await completeTrace(page, run.trace_id);
  await page.getByRole("link", { name: "Open trace" }).click();
  await expect(page.getByRole("heading", { name: "Successful execution" })).toBeVisible();
  await expect(page.getByText(`Playground · started`, { exact: false })).toBeVisible();

  const context = await browser.newContext({ baseURL });
  try {
    const desk = await context.newPage();
    await signIn(desk, analyst, analystPassword);
    await desk.getByRole("link", { name: /^Observability/ }).click();
    await expect(desk.getByRole("heading", { name: "Observability", exact: true })).toBeVisible();
    const failed = await completeTrace(desk, failureId);
    expect(failed.summary).toMatchObject({
      outcome: "failed", error_code: "ai_backend_timeout", source: "employee_assistant",
      http_status: 504, configuration_version: lowered.version,
    });
    expect(failed.execution?.configuration.timeout_seconds).toBe(1);
    expect(JSON.stringify(failed)).not.toContain(MARKER);
    await writeFile(`${OUT}/ac-trc-failed-trace.json`, `${JSON.stringify(failed, null, 2)}\n`, { flag: "wx" });

    await desk.getByLabel("Reference ID").fill(`  ${failureId.toUpperCase()}  `);
    await desk.getByRole("button", { name: "Open trace" }).click();
    await expect(desk.getByRole("heading", { name: "Failed execution" })).toBeVisible();
    await expect(desk.getByText("Model call failed. The local model did not answer within the configured request timeout. The configured timeout was 1 s.")).toBeVisible();
    const operations = desk.getByRole("list", { name: "Operations in this trace" });
    await expect(operations.getByRole("button", { name: /Model call/ })).toHaveAttribute("aria-pressed", "true");
    const selected = desk.locator('[data-slot="card"]').filter({ has: desk.getByRole("heading", { name: "Selected operation" }) });
    await expect(selected).toContainText("Failed · ai_backend_timeout");
    await expect(selected).toContainText("server.address");
    await desk.screenshot({ path: `${OUT}/ac-trc-failed-trace.png`, fullPage: true });

    await desk.getByRole("link", { name: /Open configuration history/ }).click();
    await expect(desk.getByRole("heading", { name: `Saved settings · v${lowered.version}` })).toBeVisible();
    await expect(desk.getByText("1 s", { exact: true })).toBeVisible();
    await desk.screenshot({ path: `${OUT}/ac-trc-configuration-history.png`, fullPage: true });

    const succeeded = await completeTrace(desk, successId);
    expect(succeeded.summary).toMatchObject({ outcome: "succeeded", source: "employee_assistant", http_status: 200 });
    expect(JSON.stringify(succeeded)).not.toContain(MARKER);
    await desk.goto(`/admin/traces/${successId}`);
    await expect(desk.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await expect(operations.getByRole("button", { name: /Model generation/ })).toBeVisible();
    await expect(desk.getByText(/^Most time was spent in /)).toBeVisible();
    await desk.screenshot({ path: `${OUT}/ac-trc-successful-trace.png`, fullPage: true });
    const promptVersion = succeeded.summary.prompt?.version;
    if (!promptVersion) throw new Error("The successful execution has no prompt version.");
    await desk.getByRole("link", { name: /Open prompt history/ }).click();
    await expect(desk.getByRole("button", { name: new RegExp(`^Version ${promptVersion}\\b`) })).toHaveAttribute("aria-pressed", "true");

    await desk.goto("/admin/traces");
    await desk.getByLabel("Time range").selectOption("15m");
    await desk.getByLabel("Outcome").selectOption("failed");
    await desk.getByRole("button", { name: "Search" }).click();
    const table = desk.getByRole("table");
    await expect(table.getByRole("link", { name: failureId })).toBeVisible();
    await expect(table.getByText("Succeeded", { exact: true })).toHaveCount(0);
    await expect(table.getByRole("link", { name: successId })).toHaveCount(0);
    expect(new URL(desk.url()).search).toContain("outcome=failed");
    await desk.screenshot({ path: `${OUT}/ac-trc-search-failed.png`, fullPage: true });

    await desk.getByLabel("Outcome").selectOption("");
    await desk.getByLabel("Execution source").selectOption("admin_playground");
    await desk.getByRole("button", { name: "Search" }).click();
    await expect(table.getByRole("link", { name: run.trace_id })).toBeVisible();
    await expect(table.getByRole("link", { name: successId })).toHaveCount(0);
    await expect(table.getByText("Reference application", { exact: true })).toHaveCount(0);
    await desk.screenshot({ path: `${OUT}/ac-trc-search-playground.png`, fullPage: true });

    const range = new URLSearchParams({
      start: new Date(Date.now() - 15 * 60_000).toISOString(), end: new Date().toISOString(),
      outcome: "failed", limit: "50",
    });
    const search = await desk.request.get(`/api/v1/admin/traces?${range.toString()}`);
    expect(search.status()).toBe(200);
    const body = (await search.json()) as TraceSearchResult;
    expect(body.items.map(({ trace_id }) => trace_id)).toContain(failureId);
    expect(body.items.every(({ outcome }) => outcome === "failed")).toBe(true);
    await writeFile(`${OUT}/ac-trc-search-failed.json`, `${JSON.stringify(body, null, 2)}\n`, { flag: "wx" });
  } finally {
    await context.close();
  }
});
