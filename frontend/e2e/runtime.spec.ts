import { writeFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

import type { PlaygroundResult, RuntimeVersion, Version } from "../src/features/admin/contracts";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const JAEGER = process.env.REGRESSION_JAEGER_URL;
const CONFIG = "/api/v1/admin/runtime-config";
const KEY = "business-policy-assistant";
const PROMPTS = `/api/v1/admin/prompts/${KEY}/versions`;
const MARKER = "playground-browser-marker-06da";

interface Trace {
  result: { resourceSpans: { scopeSpans: { spans: {
    name: string;
    attributes?: { key: string; value: { intValue?: string; doubleValue?: number; stringValue?: string } }[];
  }[] }[] }[] };
}

async function assertTrace(page: Page, reference: string, file: string, {
  prompt, configuration, source,
}: { prompt: number; configuration: RuntimeVersion; source: "employee_assistant" | "admin_playground" }) {
  expect(reference).toMatch(/^[a-f0-9]{32}$/);
  let captured: Trace | null = null;
  const expected = {
    "aiops.channel": source,
    "aiops.prompt.version": String(prompt),
    "aiops.config.version": String(configuration.version),
    "gen_ai.request.temperature": configuration.settings.temperature,
    "gen_ai.request.max_tokens": String(configuration.settings.max_output_tokens),
    "gen_ai.request.model": configuration.settings.model,
    "aiops.config.keep_alive": configuration.settings.keep_alive,
    "aiops.config.timeout_seconds": configuration.settings.timeout_seconds,
  };
  await expect.poll(async () => {
    const response = await page.request.get(`${JAEGER}/api/v3/traces/${reference}`);
    if (!response.ok()) return null;
    captured = (await response.json()) as Trace;
    const spans = captured.result.resourceSpans.flatMap((resource) =>
      resource.scopeSpans.flatMap((scope) => scope.spans));
    const resolver = source === "admin_playground" ? "prompt.resolve_version" : "prompt.resolve_active";
    if (!spans.some((span) => span.name === resolver)) return null;
    return ["ai_engine.execute", `chat ${configuration.settings.model}`].map((name) => {
      const attributes = spans.find((span) => span.name === name)?.attributes ?? [];
      return Object.fromEntries(attributes.filter(({ key }) => key in expected)
        .map(({ key, value }) => [key, value.intValue ?? value.doubleValue ?? value.stringValue]));
    });
  }, { timeout: 30_000 }).toEqual([expected, expected]);
  const text = JSON.stringify(captured, null, 2);
  for (const absent of [MARKER, "gen_ai.input.messages", "gen_ai.output.messages", "gen_ai.system_instructions"]) {
    expect(text).not.toContain(absent);
  }
  await writeFile(`${OUT}/${file}.json`, `${text}\n`, { flag: "wx" });
}

async function current(page: Page): Promise<RuntimeVersion> {
  const response = await page.request.get(CONFIG);
  expect(response.status()).toBe(200);
  return (await response.json()) as RuntimeVersion;
}

async function versions(page: Page): Promise<Version[]> {
  const response = await page.request.get(PROMPTS);
  expect(response.status()).toBe(200);
  return (await response.json()) as Version[];
}

test("AC-CFG and AC-PLY: save and restore live settings, and run a draft without publishing", async ({ page, baseURL }) => {
  const username = process.env.E2E_ADMIN_USERNAME;
  const password = process.env.E2E_ADMIN_PASSWORD;
  if (!username || !password || !baseURL) throw new Error("Set up the dedicated browser acceptance database.");

  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("link", { name: /^Runtime Configuration/ }).click();
  const original = await current(page);
  const active = (await versions(page)).find(({ status }) => status === "active");
  if (!active) throw new Error("Missing active employee prompt.");
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value;
  if (!csrf) throw new Error("Missing CSRF session cookie.");
  const headers = { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf };

  let updated: RuntimeVersion | null = null;
  try {
    await page.getByRole("button", { name: "Edit settings" }).click();
    const dialog = page.getByRole("dialog");
    const save = dialog.getByRole("button", { name: "Save configuration" });
    await expect(dialog.getByLabel("Local model")).toHaveValue(original.settings.model);
    await expect(save).toBeDisabled();
    const temperature = original.settings.temperature === 0.45 ? 0.55 : 0.45;
    const maxTokens = original.settings.max_output_tokens === 32 ? 48 : 32;
    await dialog.getByLabel("Temperature", { exact: true }).fill(String(temperature));
    await dialog.getByLabel("Maximum output tokens").fill(String(maxTokens));
    await dialog.getByLabel("Change note").fill("Synthetic browser configuration update.");
    await save.click();
    await expect(page.getByRole("status")).toContainText("is now active");
    updated = await current(page);
    expect(updated.version).toBeGreaterThan(original.version);
    expect(updated.settings).toEqual({ ...original.settings, temperature, max_output_tokens: maxTokens });
    await page.screenshot({ path: `${OUT}/ac-cfg-configuration.png`, fullPage: true });

    const employee = await page.request.post("/api/v1/assistant/messages", {
      data: { message: "Who handles IT support?" }, timeout: 120_000,
    });
    expect(employee.status()).toBe(200);
    const reply = (await employee.json()) as { trace_id: string; prompt: { version: number } };
    expect(reply.prompt.version).toBe(active.version);
    await assertTrace(page, reply.trace_id, "ac-cfg-updated-trace", {
      prompt: active.version, configuration: updated, source: "employee_assistant",
    });

    await page.getByRole("link", { name: /^Prompt Management/ }).click();
    await page.locator(`a[href="/admin/prompts/${KEY}"]`).click();
    await page.getByRole("button", { name: "New blank draft" }).click();
    await page.getByLabel("Business instructions").fill("Synthetic draft: offer one short workplace IT tip.");
    await page.getByRole("button", { name: "Save draft" }).click();
    await expect(page.getByRole("status")).toContainText("saved as a draft");
    const promptsBefore = await versions(page);
    const draft = promptsBefore[0];
    if (!draft) throw new Error("Missing browser test draft.");
    expect(draft.status).toBe("draft");
    await page.getByRole("link", { name: /^Playground/ }).click();
    await page.getByLabel("Prompt", { exact: true }).selectOption(KEY);
    await page.getByLabel("Prompt version").selectOption(String(draft.version));
    await expect(page.getByRole("button", { name: "Run test" })).toBeDisabled();
    await page.getByLabel("Test message").fill(`How do I request new software? ${MARKER}`);
    const response = page.waitForResponse((response) =>
      response.url().endsWith("/api/v1/admin/playground") && response.request().method() === "POST",
    { timeout: 120_000 });
    await page.getByRole("button", { name: "Run test" }).click();
    const ran = await response;
    expect(ran.status()).toBe(200);
    const run = (await ran.json()) as PlaygroundResult;
    expect(run.prompt).toEqual({ key: KEY, version: draft.version });
    expect(run.configuration).toEqual({ version: updated.version, settings: updated.settings });
    await expect(page.getByRole("heading", { name: "Model reply" })).toBeVisible();
    await expect(page.getByText(run.trace_id, { exact: true })).toBeVisible();
    await page.screenshot({ path: `${OUT}/ac-ply-playground.png`, fullPage: true });
    await assertTrace(page, run.trace_id, "ac-ply-draft-trace", {
      prompt: draft.version, configuration: updated, source: "admin_playground",
    });
    expect(await versions(page)).toEqual(promptsBefore);
    expect(await current(page)).toEqual(updated);

    await page.getByRole("link", { name: /^Runtime Configuration/ }).click();
    await page.getByRole("button", { name: `Version ${original.version}`, exact: true }).click();
    await page.getByRole("button", { name: "Restore settings" }).click();
    const restore = page.getByRole("dialog");
    await restore.getByLabel("Change note").fill("Synthetic browser configuration restore.");
    await restore.getByRole("button", { name: "Confirm restore" }).click();
    await expect(page.getByRole("status")).toContainText("is now active");
    const restored = await current(page);
    expect(restored.restored_from_version).toBe(original.version);
    expect(restored.settings).toEqual(original.settings);
    const after = await page.request.post("/api/v1/assistant/messages", {
      data: { message: "Where do I raise an IT ticket?" }, timeout: 120_000,
    });
    expect(after.status()).toBe(200);
    const next = (await after.json()) as { trace_id: string; prompt: { version: number } };
    expect(next.prompt.version).toBe(active.version);
    await assertTrace(page, next.trace_id, "ac-cfg-restored-trace", {
      prompt: active.version, configuration: restored, source: "employee_assistant",
    });

    const audit = await page.request.get("/api/v1/admin/audit-events");
    expect(audit.status()).toBe(200);
    const events = (await audit.json()) as { action: string; target_id: string; trace_id: string;
      before: { settings: unknown }; after: { settings: unknown } }[];
    expect(events.some((event) => event.trace_id === run.trace_id)).toBe(false);
    const changed = events.find((event) => event.action === "config.updated" && event.target_id === updated?.id);
    const reverted = events.find((event) => event.action === "config.restored" && event.target_id === restored.id);
    expect(changed?.before.settings).toEqual(original.settings);
    expect(changed?.after.settings).toEqual(updated.settings);
    expect(reverted?.before.settings).toEqual(updated.settings);
    expect(reverted?.after.settings).toEqual(original.settings);
    await writeFile(`${OUT}/ac-cfg-audit-events.json`, `${JSON.stringify([changed, reverted], null, 2)}\n`, { flag: "wx" });
  } finally {
    const live = await current(page);
    if (updated?.id === live.id) {
      const rollback = await page.request.post(`${CONFIG}/versions/${original.version}/restore`, {
        headers, data: { change_note: "Restore pre-test settings after browser test interruption.",
          expected_version: live.version },
      });
      expect(rollback.status()).toBe(201);
    }
  }
});
