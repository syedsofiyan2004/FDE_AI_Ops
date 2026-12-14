import { randomUUID } from "node:crypto";
import { writeFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const JAEGER = process.env.REGRESSION_JAEGER_URL;
const KEY = "business-policy-assistant";
const VERSIONS = `/api/v1/admin/prompts/${KEY}/versions`;

interface Version { id: string; version: number; status: "draft" | "active" | "archived" }
interface Event { action: string; target_id: string | null; trace_id: string | null }
interface Trace {
  result: { resourceSpans: { scopeSpans: { spans: {
    name: string;
    attributes?: { key: string; value: { intValue?: string } }[];
  }[] }[] }[] };
}

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
}

async function versions(page: Page): Promise<Version[]> {
  const response = await page.request.get(VERSIONS);
  expect(response.status()).toBe(200);
  return (await response.json()) as Version[];
}

async function csrfHeaders(page: Page, baseURL: string): Promise<Record<string, string>> {
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value ?? "";
  return { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf };
}

async function setBundles(page: Page, baseURL: string, username: string, bundles: string[]) {
  const accounts = await page.request.get("/api/v1/admin/users");
  expect(accounts.status()).toBe(200);
  const account = ((await accounts.json()) as { users: { id: string; username: string }[] }).users
    .find((user) => user.username === username);
  if (!account) throw new Error("The synthetic analyst account is missing.");
  const response = await page.request.put(`/api/v1/admin/users/${account.id}/bundles`, {
    headers: await csrfHeaders(page, baseURL), data: { bundles },
  });
  expect(response.status()).toBe(200);
}

test("AC-IAM + AC-PRM: assign access, have a second reviewer publish a prompt, verify the live trace, and roll back", async ({
  page, browser, baseURL,
}) => {
  const admin = required("E2E_ADMIN_USERNAME");
  const password = required("E2E_ADMIN_PASSWORD");
  const analyst = required("E2E_ANALYST_USERNAME");
  const analystPassword = required("E2E_ANALYST_PASSWORD");
  if (!baseURL) throw new Error("Missing browser base URL.");

  await signIn(page, admin, password);
  await page.getByRole("link", { name: /^Access Management/ }).click();
  await expect(page.getByRole("heading", { name: "Access Management" })).toBeVisible();
  const analystRow = page.getByRole("row").filter({ hasText: analyst });
  await analystRow.getByRole("button", { name: "Edit access", exact: false }).click();
  const access = page.getByRole("dialog");
  await access.getByRole("checkbox", { name: /Support analyst/ }).check();
  await access.getByRole("button", { name: "Save access" }).click();
  await expect(analystRow.getByText("Support analyst")).toBeVisible();
  await page.screenshot({ path: `${OUT}/ac-iam-user-access.png`, fullPage: true });

  const limited = await browser.newContext({ baseURL });
  try {
    const analystPage = await limited.newPage();
    await signIn(analystPage, analyst, analystPassword);
    await expect(analystPage.getByRole("link", { name: /^Access Management/ })).toHaveCount(0);
    await expect(analystPage.getByRole("button", { name: "New prompt" })).toHaveCount(0);
    expect((await analystPage.request.get("/api/v1/admin/users")).status()).toBe(403);
    await analystPage.getByRole("button", { name: "Sign out" }).click();
    await expect(analystPage.getByRole("heading", { name: "Sign in" })).toBeVisible();
  } finally {
    await limited.close();
  }

  await page.getByRole("link", { name: /^Prompt Management/ }).click();
  const uniqueKey = `synthetic-${randomUUID().slice(0, 8)}`;
  await page.getByRole("button", { name: "New prompt" }).click();
  const newPrompt = page.getByRole("dialog");
  await newPrompt.getByLabel("Name", { exact: true }).fill("Synthetic browser prompt");
  await newPrompt.getByLabel("Prompt key").fill(uniqueKey);
  await newPrompt.getByRole("button", { name: "Create prompt" }).click();
  await expect(page.getByRole("heading", { name: "Synthetic browser prompt" })).toBeVisible();
  await expect(page.getByText("No active version")).toBeVisible();

  await page.getByRole("link", { name: "All prompts" }).click();
  await page.locator(`a[href="/admin/prompts/${KEY}"]`).click();
  const original = (await versions(page)).find(({ status }) => status === "active");
  if (!original) throw new Error("The employee prompt must have an active version.");
  await expect(page.getByText(`Active: v${original.version}`, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Copy to draft" }).click();
  const editor = page.getByLabel("Business instructions");
  await expect(editor).not.toHaveValue("");
  await editor.fill("You are a synthetic IT support assistant. Keep the answer concise.");
  await page.getByLabel("Draft note").fill("Synthetic browser draft.");
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByRole("status")).toContainText("saved as a draft");
  const draft = (await versions(page))[0];
  if (!draft) throw new Error("The new draft is missing from version history.");
  expect(draft.status).toBe("draft");
  expect(draft.version).toBeGreaterThan(original.version);

  await page.getByRole("button", { name: "Compare versions" }).click();
  await expect(page.getByRole("heading", { name: "Compare versions" })).toBeVisible();
  await page.getByLabel("First version").selectOption(String(original.version));
  await page.getByLabel("Second version").selectOption(String(draft.version));
  await page.getByRole("button", { name: "Close comparison" }).click();

  // The author cannot publish their own draft; a second prompt manager reviews and publishes it.
  await expect(page.getByText("Needs a second reviewer")).toBeVisible();
  await expect(page.getByRole("button", { name: "Publish version" })).toHaveCount(0);
  const selfPublish = await page.request.post(`${VERSIONS}/${draft.version}/publish`, {
    headers: await csrfHeaders(page, baseURL),
    data: { change_note: "Synthetic self-approval.", expected_active_id: original.id },
  });
  expect(selfPublish.status()).toBe(403);

  const reviewerContext = await browser.newContext({ baseURL });
  try {
    await setBundles(page, baseURL, analyst, ["prompt_manager"]);
    const reviewer = await reviewerContext.newPage();
    await signIn(reviewer, analyst, analystPassword);
    await reviewer.goto(`/admin/prompts/${KEY}?version=${draft.version}`);
    await reviewer.getByRole("button", { name: "Publish version" }).click();
    const publish = reviewer.getByRole("dialog");
    const confirm = publish.getByRole("button", { name: "Confirm publication" });
    await expect(confirm).toBeDisabled();
    await publish.getByLabel("Change note").fill("Synthetic browser publication.");
    await confirm.click();
    await expect(reviewer.getByText(`Active: v${draft.version}`, { exact: true })).toBeVisible();
    await reviewer.screenshot({ path: `${OUT}/ac-prm-prompt-history.png`, fullPage: true });
    await reviewerContext.close();
    await page.reload();
    await expect(page.getByText(`Active: v${draft.version}`, { exact: true })).toBeVisible();

    const assistant = await page.context().newPage();
    try {
      await assistant.goto("/reference");
      await assistant.getByLabel("Your question").fill("What is the hotel limit per night?");
      await assistant.getByRole("button", { name: "Send" }).click();
      await expect(assistant.getByTestId("reply-prompt")).toHaveText(`${KEY} v${draft.version}`, { timeout: 180_000 });
      const traceId = (await assistant.getByTestId("reply-trace-id").textContent()) ?? "";
      expect(traceId).toMatch(/^[a-f0-9]{32}$/);
      let trace: Trace | null = null;
      await expect.poll(async () => {
        const result = await page.request.get(`${JAEGER}/api/v3/traces/${traceId}`);
        if (!result.ok()) return null;
        trace = (await result.json()) as Trace;
        const spans = trace.result.resourceSpans.flatMap((resource) =>
          resource.scopeSpans.flatMap((scope) => scope.spans));
        if (!["POST /api/v1/assistant/messages", "ai_engine.execute", "prompt.resolve_active"]
          .every((name) => spans.some((span) => span.name === name))) return null;
        const chat = spans.find(({ name }) => name.startsWith("chat "));
        return chat?.attributes?.find(({ key }) => key === "aiops.prompt.version")?.value.intValue;
      }, { timeout: 30_000 }).toBe(String(draft.version));
      await writeFile(`${OUT}/ac-prm-published-trace.json`, `${JSON.stringify(trace, null, 2)}\n`, { flag: "wx" });
    } finally {
      await assistant.close();
    }

    await page.getByRole("button", { name: new RegExp(`^Version ${original.version}\\s+Archived$`, "i") }).click();
    await page.getByRole("button", { name: "Roll back", exact: true }).click();
    const rollback = page.getByRole("dialog");
    await rollback.getByLabel("Change note").fill("Synthetic browser rollback.");
    await rollback.getByRole("button", { name: "Confirm rollback" }).click();
    await expect(page.getByText(`Active: v${original.version}`, { exact: true })).toBeVisible();
    const restored = await page.request.post("/api/v1/assistant/messages", {
      data: { message: "Who handles IT support?" }, timeout: 120_000,
    });
    expect(restored.status()).toBe(200);
    const restoredBody = (await restored.json()) as { prompt: { version: number } };
    expect(restoredBody.prompt.version).toBe(original.version);

    const auditReply = await page.request.get("/api/v1/admin/audit-events");
    expect(auditReply.status()).toBe(200);
    const events = (await auditReply.json()) as Event[];
    const lifecycle = events.filter((event) =>
      (event.target_id === draft.id && ["prompt.version_created", "prompt.published"].includes(event.action)) ||
      (event.target_id === original.id && event.action === "prompt.rolled_back")).slice(0, 3).reverse();
    expect(lifecycle.map(({ action }) => action)).toEqual([
      "prompt.version_created", "prompt.published", "prompt.rolled_back",
    ]);
    expect(lifecycle.every(({ trace_id }) => /^[a-f0-9]{32}$/.test(trace_id ?? ""))).toBe(true);
    await writeFile(`${OUT}/ac-prm-audit-events.json`, `${JSON.stringify(lifecycle, null, 2)}\n`, { flag: "wx" });
  } finally {
    await reviewerContext.close();
    await setBundles(page, baseURL, analyst, ["support_analyst"]);
    if ((await versions(page)).find(({ status }) => status === "active")?.id === draft.id) {
      const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value ?? "";
      const restore = await page.request.post(`${VERSIONS}/${original.version}/publish`, {
        headers: { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf },
        data: { change_note: "Restore the pre-test version after a browser-test interruption.", expected_active_id: draft.id },
      });
      expect(restore.status()).toBe(200);
    }
  }
});
