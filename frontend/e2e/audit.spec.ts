import { writeFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

import type { AuditEvent, RuntimeVersion, TraceDetail } from "../src/features/admin/contracts";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const CONFIG = "/api/v1/admin/runtime-config";
const AUDIT = "/api/v1/admin/audit-events";
const FAULT_NOTE = "Synthetic recovery drill: set a one-second model timeout.";
const RESTORE_NOTE = "Synthetic recovery drill: restore the last working settings.";

function credentials(role: "ADMIN" | "ANALYST"): [string, string] {
  const username = process.env[`E2E_${role}_USERNAME`];
  const password = process.env[`E2E_${role}_PASSWORD`];
  if (!username || !password) throw new Error("Provision the synthetic browser accounts first.");
  return [username, password];
}

async function signIn(page: Page, [username, password]: [string, string]) {
  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Prompts", exact: true })).toBeVisible();
}

async function active(page: Page): Promise<RuntimeVersion> {
  const response = await page.request.get(CONFIG);
  expect(response.status()).toBe(200);
  return await response.json() as RuntimeVersion;
}

async function trace(page: Page, id: string): Promise<TraceDetail> {
  let detail: TraceDetail | undefined;
  await expect.poll(async () => {
    const response = await page.request.get(`/api/v1/admin/traces/${id}`);
    if (response.status() !== 200) return response.status();
    detail = await response.json() as TraceDetail;
    return detail.summary.complete && detail.summary.outcome !== "unknown" ? 200 : 206;
  }, { timeout: 60_000 }).toBe(200);
  if (!detail) throw new Error("No genuine trace was returned.");
  return detail;
}

function dateInput(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

async function send(page: Page, message: string, outcome: "reply" | "error"): Promise<string> {
  await page.goto("/");
  await page.getByLabel("Your question").fill(message);
  await page.getByRole("button", { name: "Send" }).click();
  const reference = page.getByTestId(`${outcome}-trace-id`);
  await expect(reference).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  return (await reference.textContent()) ?? "";
}

test("AC-AUD @handover: diagnose a live timeout, restore configuration, and review the audit trail", async ({ page, browser, baseURL }) => {
  if (!baseURL) throw new Error("Set up the local handover stack.");
  const admin = credentials("ADMIN");
  const auditUser = credentials("ANALYST");
  const started = new Date();
  await signIn(page, admin);
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value;
  if (!csrf) throw new Error("Missing CSRF session cookie.");
  const headers = { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf };
  const original = await active(page);
  const employee = await page.context().newPage();
  let faulty: RuntimeVersion | undefined;
  try {
    await page.getByRole("link", { name: "Configuration", exact: true }).click();
    await page.getByRole("button", { name: "Edit settings" }).click();
    const editor = page.getByRole("dialog");
    await editor.getByLabel("Request timeout (seconds)", { exact: true }).fill("1");
    await editor.getByLabel("Maximum output tokens").fill("1024");
    await editor.getByLabel("Change note").fill(FAULT_NOTE);
    await editor.getByRole("button", { name: "Save configuration" }).click();
    await expect(page.getByRole("status")).toContainText("is now active");
    faulty = await active(page);

    const failureId = await send(employee, "Give a detailed step-by-step guide for troubleshooting VPN sign-in on a fictional work laptop.", "error");
    const failed = await trace(page, failureId);
    expect(failed.summary).toMatchObject({ outcome: "failed", error_code: "ai_backend_timeout", http_status: 504, configuration_version: faulty.version });
    await page.getByRole("link", { name: "Traces", exact: true }).click();
    await page.getByLabel("Reference ID").fill(failureId);
    await page.getByRole("button", { name: "Open trace" }).click();
    await expect(page.getByRole("heading", { name: "Failed execution" })).toBeVisible();
    await expect(page.getByText(/configured timeout was 1 s/)).toBeVisible();
    await page.screenshot({ path: `${OUT}/ac-aud-timeout.png`, fullPage: true });

    const failingConfig = page.getByRole("link", { name: "Open configuration history" });
    await expect(failingConfig).toHaveAttribute("href", `/admin/configuration?version=${faulty.version}&revisionId=${faulty.id}`);
    await failingConfig.click();
    await expect(page.getByRole("heading", { name: `Current settings · v${faulty.version}` })).toBeVisible();
    await page.getByRole("button", { name: `Version ${original.version}`, exact: true }).click();
    await page.getByRole("button", { name: "Restore settings" }).click();
    await page.getByRole("dialog").getByLabel("Change note").fill(RESTORE_NOTE);
    await page.getByRole("button", { name: "Confirm restore" }).click();
    await expect(page.getByRole("status")).toContainText("is now active");
    const restored = await active(page);
    expect(restored.restored_from_version).toBe(original.version);
    expect(restored.settings).toEqual(original.settings);

    const successId = await send(employee, "In one sentence, where can I ask for IT help?", "reply");
    const recovered = await trace(page, successId);
    expect(recovered.summary).toMatchObject({ outcome: "succeeded", http_status: 200, configuration_version: restored.version });
    await page.goto(`/admin/traces/${successId}`);
    await expect(page.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await page.screenshot({ path: `${OUT}/ac-aud-recovered.png`, fullPage: true });

    const accounts = await page.request.get("/api/v1/admin/users");
    expect(accounts.status()).toBe(200);
    const { users } = await accounts.json() as { users: { id: string; username: string; bundles: string[] }[] };
    const account = users.find(({ username }) => username === auditUser[0]);
    if (!account) throw new Error("Missing synthetic audit account.");
    // This is the disposable acceptance database. Keep the Auditor role separate from trace access.
    const assignment = await page.request.put(`/api/v1/admin/users/${account.id}/bundles`, { headers, data: { bundles: ["auditor"] } });
    expect(assignment.status()).toBe(200);
    const context = await browser.newContext({ baseURL });
    try {
      const desk = await context.newPage();
      await signIn(desk, auditUser);
      await desk.getByRole("link", { name: "Audit history", exact: true }).click();
      await desk.getByLabel("Actor username").fill(admin[0]);
      await desk.getByLabel("From date").fill(dateInput(started));
      await desk.getByLabel("Through date").fill(dateInput(new Date()));
      await desk.getByLabel("Action", { exact: true }).selectOption("config.restored");
      await desk.getByRole("button", { name: "Apply filters" }).click();
      const restoreRow = desk.getByRole("row").filter({ hasText: `Runtime configuration · v${restored.version}` });
      await restoreRow.getByRole("button", { name: "View details" }).click();
      const details = desk.getByRole("region", { name: "Event details" });
      await expect(details.getByText(RESTORE_NOTE)).toBeVisible();
      const timeout = details.getByRole("row").filter({ hasText: "Request timeout (s)" });
      await expect(timeout.getByRole("cell")).toHaveText(["1", String(original.settings.timeout_seconds)]);
      await expect(details.getByRole("link", { name: "Open request trace" })).toHaveCount(0);
      await expect(desk.getByRole("link", { name: "Traces", exact: true })).toHaveCount(0);
      expect((await desk.request.get(`/api/v1/admin/traces/${successId}`)).status()).toBe(403);
      await desk.screenshot({ path: `${OUT}/ac-aud-restore-details.png`, fullPage: true });
      const restoredConfig = details.getByRole("link", { name: "Open configuration history" });
      await expect(restoredConfig).toHaveAttribute("href", `/admin/configuration?version=${restored.version}&revisionId=${restored.id}`);
      await restoredConfig.click();
      await expect(desk.getByRole("heading", { name: `Current settings · v${restored.version}` })).toBeVisible();
      await expect(desk.getByRole("button", { name: "Edit settings" })).toHaveCount(0);
    } finally {
      await context.close();
      const reset = await page.request.put(`/api/v1/admin/users/${account.id}/bundles`, {
        headers, data: { bundles: account.bundles },
      });
      expect(reset.status()).toBe(200);
    }

    const auditResponse = await page.request.get(`${AUDIT}?actor=${encodeURIComponent(admin[0])}&target_type=runtime_config_version`);
    expect(auditResponse.status()).toBe(200);
    const events = await auditResponse.json() as AuditEvent[];
    const event = events.find((item) => item.target_id === restored.id && item.action === "config.restored");
    const fault = events.find((item) => item.target_id === faulty?.id && item.action === "config.updated");
    if (!event?.trace_id || !fault?.trace_id) throw new Error("Missing a genuine audit event.");
    expect(event.before?.settings).toEqual(faulty.settings);
    expect(event.after?.settings).toEqual(original.settings);
    const mutation = await trace(page, event.trace_id);
    expect(mutation.summary).toMatchObject({ outcome: "succeeded", http_status: 201 });
    expect(mutation.execution).toBeNull();
    await page.getByRole("link", { name: "Audit history", exact: true }).click();
    await page.getByRole("row").filter({ hasText: `Runtime configuration · v${restored.version}` })
      .getByRole("button", { name: "View details" }).click();
    await page.getByRole("link", { name: "Open request trace" }).click();
    await expect(page.getByRole("heading", { name: "Successful request" })).toBeVisible();
    await writeFile(`${OUT}/ac-aud-recovery.json`, `${JSON.stringify({
      failed: failed.summary, recovered: recovered.summary, audit: [fault, event], restoration_request: mutation.summary,
    }, null, 2)}\n`, { flag: "wx" });
  } finally {
    if (faulty && (await active(page)).id === faulty.id) {
      const reset = await page.request.post(`${CONFIG}/versions/${original.version}/restore`, {
        headers, data: { expected_version: faulty.version, change_note: "End the interrupted synthetic recovery drill." },
      });
      expect(reset.status()).toBe(201);
    }
    await employee.close();
  }
});
