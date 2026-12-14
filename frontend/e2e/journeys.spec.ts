/**
 * FDE connected journeys J1 to J4, driven through the real UI against the real API, PostgreSQL, Ollama and
 * Jaeger. Nothing is stubbed. Like the other browser specs they need the synthetic administrator and analyst
 * accounts of a disposable stack; every change they make is reversed in a `finally` block.
 */
import { writeFile } from "node:fs/promises";

import { expect, test, type BrowserContext, type Page } from "@playwright/test";

import type { AuditEvent, PlaygroundResult, RuntimeVersion, TraceDetail, Version } from "../src/features/admin/contracts";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const KEY = "business-policy-assistant";
const CONFIG = "/api/v1/admin/runtime-config";
const USERS = "/api/v1/admin/users";
const VERSIONS = `/api/v1/admin/prompts/${KEY}/versions`;

// Playwright actions have no default timeout; bound them so a missing control fails fast instead of hanging a run.
test.use({ actionTimeout: 30_000, navigationTimeout: 30_000 });

interface Account { id: string; username: string; bundles: string[] }

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

const credentials = (role: "ADMIN" | "ANALYST"): [string, string] => [required(`E2E_${role}_USERNAME`), required(`E2E_${role}_PASSWORD`)];

async function signIn(page: Page, [username, password]: [string, string]) {
  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
}

async function csrfHeaders(page: Page, baseURL: string): Promise<Record<string, string>> {
  const csrf = (await page.context().cookies()).find(({ name }) => name === "aiops_csrf")?.value;
  if (!csrf) throw new Error("Missing CSRF session cookie.");
  return { Origin: new URL(baseURL).origin, "X-CSRF-Token": csrf };
}

async function grantClipboard(context: BrowserContext, baseURL: string) {
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(baseURL).origin });
}

const readClipboard = (page: Page) => page.evaluate<string>("navigator.clipboard.readText()");

async function listAccounts(page: Page): Promise<Account[]> {
  const response = await page.request.get(USERS);
  expect(response.status()).toBe(200);
  return ((await response.json()) as { users: Account[] }).users;
}

async function setBundles(page: Page, baseURL: string, account: Account, bundles: string[]) {
  const response = await page.request.put(`${USERS}/${account.id}/bundles`, {
    headers: await csrfHeaders(page, baseURL), data: { bundles },
  });
  expect(response.status()).toBe(200);
}

/** Export is batched, so poll the explorer API until Jaeger holds every span of the trace. */
async function completeTrace(page: Page, traceId: string): Promise<TraceDetail> {
  const holder: { detail: TraceDetail | null } = { detail: null };
  await expect.poll(async () => {
    const response = await page.request.get(`/api/v1/admin/traces/${traceId}`);
    if (response.status() !== 200) return response.status();
    holder.detail = (await response.json()) as TraceDetail;
    return holder.detail.summary.complete && holder.detail.summary.outcome !== "unknown" ? "complete" : "partial";
  }, { timeout: 60_000 }).toBe("complete");
  if (!holder.detail) throw new Error(`Trace ${traceId} was not returned.`);
  return holder.detail;
}

async function current(page: Page): Promise<RuntimeVersion> {
  const response = await page.request.get(CONFIG);
  expect(response.status()).toBe(200);
  return (await response.json()) as RuntimeVersion;
}

async function versions(page: Page): Promise<Version[]> {
  const response = await page.request.get(VERSIONS);
  expect(response.status()).toBe(200);
  return (await response.json()) as Version[];
}

async function auditEvents(page: Page, query: string): Promise<AuditEvent[]> {
  const response = await page.request.get(`/api/v1/admin/audit-events?${query}`);
  expect(response.status()).toBe(200);
  return (await response.json()) as AuditEvent[];
}

async function askEmployee(page: Page, question: string, outcome: "reply" | "error"): Promise<string> {
  await page.goto("/reference");
  await page.getByLabel("Your question").fill(question);
  await page.getByRole("button", { name: "Send" }).click();
  const reference = page.getByTestId(`${outcome}-trace-id`);
  await expect(reference).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  await page.getByText("Technical details", { exact: true }).click();
  await expect(reference).toBeVisible();
  return (await reference.textContent()) ?? "";
}

/** Section names only; each link also carries a short task description. */
async function navigationLinks(page: Page): Promise<string[]> {
  const links = page.getByRole("navigation", { name: "Workspace sections" }).getByRole("link");
  const names = await links.locator("span > span:first-child").allTextContents();
  return names.map((name) => name.trim());
}

test("J1: an employee's reference ID takes an analyst to the exact versions and back to the same search", async ({
  page, browser, baseURL,
}) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  const admin = credentials("ADMIN");
  const analyst = credentials("ANALYST");
  await signIn(page, admin);
  const analystAccount = (await listAccounts(page)).find(({ username }) => username === analyst[0]);
  if (!analystAccount) throw new Error("The synthetic analyst account is missing.");
  const originalBundles = analystAccount.bundles;
  const context = await browser.newContext({ baseURL });
  try {
    // Reference application: a suggested question only fills the composer; the question is sent deliberately.
    const employee = await page.context().newPage();
    await grantClipboard(employee.context(), baseURL);
    let sent = 0;
    employee.on("request", (request) => { if (request.url().endsWith("/api/v1/assistant/messages")) sent += 1; });
    await employee.goto("/reference");
    await employee.getByRole("group", { name: "Suggested questions" }).getByRole("button", { name: "Can I take a taxi?" }).click();
    await expect(employee.getByLabel("Your question")).toHaveValue("Can I take a taxi?");
    expect(sent).toBe(0);
    await employee.getByLabel("Your question").fill("What is the hotel limit per night?");
    expect(sent).toBe(0);
    await employee.getByRole("button", { name: "Send" }).click();
    const reference = employee.getByTestId("reply-trace-id");
    await expect(reference).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
    await expect(reference).toBeHidden();
    await employee.getByText("Technical details", { exact: true }).click();
    await expect(reference).toBeVisible();
    const referenceId = (await reference.textContent()) ?? "";
    expect(sent).toBe(1);
    await employee.getByRole("button", { name: "Copy reference ID" }).click();
    await expect.poll(() => readClipboard(employee)).toBe(referenceId);
    await expect(employee.getByText("Reference ID copied.")).toBeAttached();
    await employee.screenshot({ path: `${OUT}/j1-employee-reply.png`, fullPage: true });
    await employee.close();

    // An account with no bundles cannot reach the trace, in the UI or the API.
    await setBundles(page, baseURL, analystAccount, []);
    const deniedContext = await browser.newContext({ baseURL });
    const denied = await deniedContext.newPage();
    await signIn(denied, analyst);
    await expect(denied.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
    expect(await navigationLinks(denied)).toEqual(["Overview", "Reference Application"]);
    await denied.goto(`/admin/traces/${referenceId}`);
    await expect(denied.getByRole("heading", { name: "Access not available" })).toBeVisible();
    await expect(denied.getByText(referenceId)).toHaveCount(0);
    expect((await denied.request.get(`/api/v1/admin/traces/${referenceId}`)).status()).toBe(403);
    await deniedContext.close();

    // The Support analyst bundle grants trace, prompt and configuration reading, nothing more.
    await setBundles(page, baseURL, analystAccount, ["support_analyst"]);
    const desk = await context.newPage();
    await grantClipboard(context, baseURL);
    await signIn(desk, analyst);
    const truth = await completeTrace(desk, referenceId);
    const promptVersion = truth.summary.prompt?.version;
    const configurationVersion = truth.summary.configuration_version;
    if (!promptVersion || !configurationVersion) throw new Error("The execution has no recorded versions.");

    let interactions = 0;
    const started = Date.now();
    await desk.getByRole("link", { name: /^Observability/ }).click(); interactions += 1;
    await desk.getByLabel("Time range").selectOption("15m"); interactions += 1;
    await desk.getByLabel("Outcome").selectOption("succeeded"); interactions += 1;
    await desk.getByRole("button", { name: "Search" }).click(); interactions += 1;
    const table = desk.getByRole("table");
    await expect(table.getByRole("link", { name: referenceId })).toBeVisible();
    await table.getByRole("link", { name: referenceId }).click(); interactions += 1;
    await expect(desk.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await expect(desk.getByText(referenceId, { exact: true })).toBeVisible();

    await desk.getByRole("link", { name: /Open prompt history/ }).click(); interactions += 1;
    await expect(desk).toHaveURL(new RegExp(`/admin/prompts/${KEY}\\?version=${promptVersion}&revisionId=[a-f0-9-]{36}$`));
    await expect(desk.getByRole("button", { name: new RegExp(`^Version ${promptVersion}\\b`) })).toHaveAttribute("aria-pressed", "true");
    const seconds = Math.round((Date.now() - started) / 100) / 10;
    await desk.screenshot({ path: `${OUT}/j1-exact-prompt-version.png`, fullPage: true });

    await desk.goBack();
    await expect(desk.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await desk.getByRole("link", { name: /Open configuration history/ }).click();
    await expect(desk).toHaveURL(new RegExp(`/admin/configuration\\?version=${configurationVersion}&revisionId=[a-f0-9-]{36}$`));
    await expect(desk.getByRole("button", { name: new RegExp(`^Version ${configurationVersion}\\b`) })).toHaveAttribute("aria-pressed", "true");
    await desk.goBack();
    await expect(desk.getByRole("heading", { name: "Successful execution" })).toBeVisible();

    // Back to results restores the filters the analyst had applied.
    await desk.getByRole("link", { name: "Back to results" }).click();
    await expect(desk).toHaveURL(/outcome=succeeded/);
    await expect(desk).toHaveURL(/range=15m/);
    await expect(desk.getByLabel("Outcome")).toHaveValue("succeeded");
    await expect(desk.getByLabel("Time range")).toHaveValue("15m");
    await expect(desk.getByRole("table").getByRole("link", { name: referenceId })).toBeVisible();
    await expect(desk.getByRole("list", { name: "Applied filters" }).getByText("Outcome: Succeeded")).toBeVisible();

    // Reference lookup: paste the ID, no filters needed.
    await desk.goto("/admin/traces");
    await desk.getByLabel("Reference ID").fill(`  ${referenceId.toUpperCase()}  `);
    await desk.getByRole("button", { name: "Open trace" }).click();
    await expect(desk.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await desk.getByRole("button", { name: "Copy reference ID" }).click();
    await expect.poll(() => readClipboard(desk)).toBe(referenceId);
    await writeFile(`${OUT}/j1-metrics.json`, `${JSON.stringify({
      journey: "J1", analystInteractionsToExactVersionHistory: interactions, secondsFromTracesToVersionHistory: seconds,
      note: "Observed in one automated run on a local workstation; not a claim of reduction.",
    }, null, 2)}\n`, { flag: "wx" });
  } finally {
    await setBundles(page, baseURL, analystAccount, originalBundles);
    await context.close();
  }
});

test("J2: a draft is compared, tested and traced without changing what employees get; a second reviewer publishes it with a note", async ({
  page, browser, baseURL,
}) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  await signIn(page, credentials("ADMIN"));
  await grantClipboard(page.context(), baseURL);
  const headers = await csrfHeaders(page, baseURL);
  const original = (await versions(page)).find(({ status }) => status === "active");
  if (!original) throw new Error("The employee prompt must have an active version.");
  const reviewerAccount = (await listAccounts(page)).find(({ username }) => username === credentials("ANALYST")[0]);
  if (!reviewerAccount) throw new Error("The synthetic analyst account is missing.");
  const reviewerBundles = reviewerAccount.bundles;
  const reviewerContext = await browser.newContext({ baseURL });
  const addition = "Synthetic journey instruction: answer in plain language.";
  const note = "Synthetic journey publication.";
  let draftVersion: Version | undefined;
  try {
    await page.goto(`/admin/prompts/${KEY}`);
    await expect(page.getByText(`Active: v${original.version}`)).toBeVisible();
    await page.getByRole("button", { name: "Copy to draft" }).click();
    await page.getByLabel("Business instructions").fill(`${original.system_prompt}\n${addition}`);
    await page.getByLabel("Draft note").fill("Synthetic journey draft.");
    await page.getByRole("button", { name: "Save draft" }).click();
    await expect(page.getByRole("status")).toContainText("saved as a draft");
    draftVersion = (await versions(page))[0];
    if (!draftVersion || draftVersion.status !== "draft") throw new Error("The synthetic draft was not saved.");
    expect(draftVersion.version).toBeGreaterThan(original.version);

    // The draft is clearly not what employees receive, and its difference from the active text is shown.
    await expect(page.getByText(`In use: v${original.version}`)).toBeVisible();
    await expect(page.getByText(/Testing it in the Playground does not publish it/)).toBeVisible();
    await page.getByRole("button", { name: "Compare with active" }).click();
    await expect(page.getByRole("heading", { name: "Compare versions" })).toBeVisible();
    await expect(page.getByLabel("First version")).toHaveValue(String(original.version));
    await expect(page.getByLabel("Second version")).toHaveValue(String(draftVersion.version));
    await expect(page.getByText("Lines only in the first version: 0. Lines only in the second version: 1.", { exact: false })).toBeVisible();
    await page.screenshot({ path: `${OUT}/j2-compare-with-active.png`, fullPage: true });
    await page.getByRole("button", { name: "Close comparison" }).click();

    // Test the draft in the playground, carrying the prompt and version across.
    await page.getByRole("button", { name: "Test in Playground" }).click();
    await expect(page).toHaveURL(new RegExp(`/admin/playground\\?prompt=${KEY}&version=${draftVersion.version}$`));
    await expect(page.getByLabel("Prompt version")).toHaveValue(String(draftVersion.version));
    await expect(page.getByText("Draft selected")).toBeVisible();
    await expect(page.getByText("Current runtime configuration", { exact: true })).toBeVisible();
    await page.getByLabel("Test message").fill("What is the hotel limit per night?");
    const ran = page.waitForResponse((response) =>
      response.url().endsWith("/api/v1/admin/playground") && response.request().method() === "POST", { timeout: 180_000 });
    await page.getByRole("button", { name: "Run test" }).click();
    const run = (await (await ran).json()) as PlaygroundResult;
    expect(run.prompt).toEqual({ key: KEY, version: draftVersion.version });
    await expect(page.getByRole("heading", { name: "Model reply" })).toBeVisible();
    await expect(page.getByText(`Prompt v${draftVersion.version} · Configuration v${run.configuration.version}`)).toBeVisible();
    await expect(page.getByText(run.trace_id, { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Copy reference ID" }).click();
    await expect.poll(() => readClipboard(page)).toBe(run.trace_id);
    await page.screenshot({ path: `${OUT}/j2-playground-draft-result.png`, fullPage: true });

    // The genuine trace records exactly that draft, as an admin playground execution.
    const trace = await completeTrace(page, run.trace_id);
    expect(trace.summary).toMatchObject({ source: "admin_playground", outcome: "succeeded" });
    await page.getByRole("link", { name: "Open trace" }).click();
    await expect(page.getByRole("heading", { name: "Successful execution" })).toBeVisible();
    await expect(page.getByRole("link", { name: /Open prompt history/ })).toHaveAttribute("href", `/admin/prompts/${KEY}?version=${draftVersion.version}&revisionId=${draftVersion.id}`);

    // What employees receive did not change.
    const afterTest = await versions(page);
    expect(afterTest.find(({ status }) => status === "active")?.id).toBe(original.id);
    expect(afterTest.find(({ id }) => id === draftVersion?.id)?.status).toBe("draft");
    const employee = await page.request.post("/api/v1/assistant/messages", { data: { message: "Who handles IT support?" }, timeout: 180_000 });
    expect(employee.status()).toBe(200);
    expect(((await employee.json()) as { prompt: { version: number } }).prompt.version).toBe(original.version);

    // The author cannot publish their own draft, in the UI or the API.
    await page.goto(`/admin/prompts/${KEY}?version=${draftVersion.version}`);
    await expect(page.getByText("Needs a second reviewer")).toBeVisible();
    await expect(page.getByRole("button", { name: "Publish version" })).toHaveCount(0);
    const selfPublish = await page.request.post(`${VERSIONS}/${draftVersion.version}/publish`, {
      headers, data: { change_note: "Synthetic self-approval.", expected_active_id: original.id },
    });
    expect(selfPublish.status()).toBe(403);
    expect(((await selfPublish.json()) as { error: { code: string } }).error.code).toBe("prompt_self_publish_forbidden");

    // A second prompt manager reviews it. Publishing needs consequence-aware confirmation and a note; cancelling changes nothing.
    await setBundles(page, baseURL, reviewerAccount, ["prompt_manager"]);
    const reviewer = await reviewerContext.newPage();
    await signIn(reviewer, credentials("ANALYST"));
    await reviewer.goto(`/admin/prompts/${KEY}?version=${draftVersion.version}`);
    await reviewer.getByRole("button", { name: "Publish version" }).click();
    const dialog = reviewer.getByRole("dialog");
    await expect(dialog.getByText(`Version ${draftVersion.version} will replace version ${original.version} as the active version.`)).toBeVisible();
    await expect(dialog.getByText("Not approved for unrestricted use", { exact: true })).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Confirm publication" })).toBeDisabled();
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toHaveCount(0);
    expect((await versions(page)).find(({ status }) => status === "active")?.id).toBe(original.id);

    await reviewer.getByRole("button", { name: "Publish version" }).click();
    await reviewer.getByRole("dialog").getByLabel("Change note").fill(note);
    await reviewer.getByRole("dialog").getByRole("button", { name: "Confirm publication" }).click();
    await expect(reviewer.getByText(`Active: v${draftVersion.version}`)).toBeVisible();
    const published = await page.request.post("/api/v1/assistant/messages", { data: { message: "Who handles IT support?" }, timeout: 180_000 });
    expect(((await published.json()) as { prompt: { version: number } }).prompt.version).toBe(draftVersion.version);

    // The audit record matches the mutation and links back to the exact version.
    const events = await auditEvents(page, "action=prompt.published&limit=5");
    const publishedEvent = events.find((event) => event.target_id === draftVersion?.id);
    expect(publishedEvent?.change_note).toBe(note);
    expect(publishedEvent?.trace_id).toMatch(/^[a-f0-9]{32}$/);
    await page.goto("/admin/audit?action=prompt.published");
    await page.getByRole("row").filter({ hasText: `${KEY} · v${draftVersion.version}` }).getByRole("button", { name: "View details" }).click();
    const details = page.getByRole("region", { name: "Event details" });
    await expect(details.getByText(note)).toBeVisible();
    await expect(details.getByRole("link", { name: "Open prompt history" }))
      .toHaveAttribute("href", `/admin/prompts/${KEY}?version=${draftVersion.version}&revisionId=${draftVersion.id}`);
    await page.screenshot({ path: `${OUT}/j2-audit-publication.png`, fullPage: true });

    // Roll back to the earlier version with a note.
    await page.goto(`/admin/prompts/${KEY}?version=${original.version}`);
    await page.getByRole("button", { name: "Roll back", exact: true }).click();
    await page.getByRole("dialog").getByLabel("Change note").fill("Synthetic journey rollback.");
    await page.getByRole("dialog").getByRole("button", { name: "Confirm rollback" }).click();
    await expect(page.getByText(`Active: v${original.version}`, { exact: true })).toBeVisible();
    expect((await auditEvents(page, "action=prompt.rolled_back&limit=5")).some((event) => event.target_id === original.id)).toBe(true);
  } finally {
    await reviewerContext.close();
    await setBundles(page, baseURL, reviewerAccount, reviewerBundles);
    const active = (await versions(page)).find(({ status }) => status === "active");
    if (active?.id !== original.id) {
      const restore = await page.request.post(`${VERSIONS}/${original.version}/publish`, {
        headers, data: { change_note: "Restore the pre-test version after an interrupted browser journey.", expected_active_id: active?.id ?? null },
      });
      expect(restore.status()).toBe(200);
    }
  }
});

test("J3: a model timeout is diagnosed from its reference ID, recovered by restoring settings, and audited", async ({
  page, browser, baseURL,
}) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  const admin = credentials("ADMIN");
  const analyst = credentials("ANALYST");
  await signIn(page, admin);
  await grantClipboard(page.context(), baseURL);
  const headers = await csrfHeaders(page, baseURL);
  const original = await current(page);
  const analystAccount = (await listAccounts(page)).find(({ username }) => username === analyst[0]);
  if (!analystAccount) throw new Error("The synthetic analyst account is missing.");
  const originalBundles = analystAccount.bundles;
  const context = await browser.newContext({ baseURL });
  let faulty: RuntimeVersion | undefined;
  try {
    // Fault: a one-second timeout, reviewed before it is saved.
    await page.goto("/admin/configuration");
    await page.getByRole("button", { name: "Edit settings" }).click();
    const edit = page.getByRole("dialog");
    await edit.getByLabel("Request timeout (seconds)", { exact: true }).fill("1");
    await edit.getByLabel("Maximum output tokens").fill("1024");
    const review = edit.getByRole("region", { name: "Review before saving" });
    await expect(review).toContainText(`Request timeout: ${original.settings.timeout_seconds} s → 1 s`);
    await expect(review).toContainText(`Saving creates version ${original.version + 1}`);
    await edit.getByLabel("Change note").fill("Synthetic recovery drill: set a one-second model timeout.");
    await edit.getByRole("button", { name: "Save configuration" }).click();
    await expect(page.getByRole("status")).toContainText("is now active");
    faulty = await current(page);
    expect(faulty.settings.timeout_seconds).toBe(1);

    // The employee gets a reference ID for a real timeout, and can copy it.
    const employee = await page.context().newPage();
    const failureId = await askEmployee(employee, "Explain every hotel, meal and taxi rule in detail, step by step.", "error");
    await employee.getByRole("button", { name: "Copy reference ID" }).click();
    await expect.poll(() => readClipboard(employee)).toBe(failureId);
    await expect(employee.getByRole("alert")).toContainText("Your question is still in the box below");
    await employee.screenshot({ path: `${OUT}/j3-employee-error.png`, fullPage: true });
    await employee.close();

    // Diagnose from the ID alone.
    const failed = await completeTrace(page, failureId);
    expect(failed.summary).toMatchObject({ outcome: "failed", error_code: "ai_backend_timeout", http_status: 504, configuration_version: faulty.version });
    await page.goto("/admin/traces");
    await page.getByLabel("Reference ID").fill(failureId);
    await page.getByRole("button", { name: "Open trace" }).click();
    await expect(page.getByRole("heading", { name: "Failed execution" })).toBeVisible();
    await expect(page.getByText(/configured timeout was 1 s/)).toBeVisible();
    await page.screenshot({ path: `${OUT}/j3-trace-timeout.png`, fullPage: true });

    // Follow the exact configuration, compare it with the last working one, and restore that.
    await page.getByRole("link", { name: "Open configuration history" }).click();
    await expect(page).toHaveURL(new RegExp(`/admin/configuration\\?version=${faulty.version}&revisionId=${faulty.id}$`));
    await expect(page.getByRole("heading", { name: `Current settings · v${faulty.version}` })).toBeVisible();
    await page.getByRole("button", { name: `Version ${original.version}`, exact: true }).click();
    await expect(page.getByRole("heading", { name: `Saved settings · v${original.version}` })).toBeVisible();
    const timeoutRow = page.getByRole("row", { name: /Request timeout/ });
    await expect(timeoutRow).toContainText(`${original.settings.timeout_seconds} s`);
    await expect(timeoutRow).toContainText("1 s");
    await expect(timeoutRow).toContainText("Differs");
    await page.getByRole("button", { name: "Restore settings" }).click();
    const restore = page.getByRole("dialog");
    await expect(restore.getByRole("columnheader", { name: `After restore (new v${faulty.version + 1})` })).toBeVisible();
    await expect(restore.getByText(/The next reference application and Playground execution will use the restored values/)).toBeVisible();
    await expect(restore.getByText(/The published prompt and policy text do not change/)).toBeVisible();
    const activePrompt = (await versions(page)).find(({ status }) => status === "active");
    if (!activePrompt) throw new Error("The Policy Assistant has no published prompt.");
    await page.screenshot({ path: `${OUT}/j3-restore-dialog.png` });
    await restore.getByLabel("Change note").fill("Synthetic recovery drill: restore the last working settings.");
    await restore.getByRole("button", { name: "Confirm restore" }).click();
    await expect(page.getByRole("status")).toContainText("is now active");
    const restored = await current(page);
    expect(restored.version).toBe(faulty.version + 1);
    expect(restored.restored_from_version).toBe(original.version);
    expect(restored.settings).toEqual(original.settings);

    // The next real request succeeds on the new revision, as a separate trace.
    const recoveredId = await askEmployee(await page.context().newPage(), "In one sentence, what is the hotel limit per night?", "reply");
    const recovered = await completeTrace(page, recoveredId);
    expect(recovered.summary).toMatchObject({
      outcome: "succeeded", http_status: 200, configuration_version: restored.version,
      prompt: { key: KEY, version: activePrompt.version, version_id: activePrompt.id },
    });
    expect(recoveredId).not.toBe(failureId);

    // An auditor sees before and after, the note, and no way to the employee trace.
    await setBundles(page, baseURL, analystAccount, ["auditor"]);
    const auditor = await context.newPage();
    await signIn(auditor, analyst);
    expect(await navigationLinks(auditor)).toEqual(["Overview", "Prompt Management", "Runtime Configuration", "Reference Application", "Change History"]);
    await auditor.goto("/admin/audit?action=config.restored");
    await auditor.getByRole("row").filter({ hasText: `Runtime configuration · v${restored.version}` }).getByRole("button", { name: "View details" }).click();
    const details = auditor.getByRole("region", { name: "Event details" });
    await expect(details.getByText("Synthetic recovery drill: restore the last working settings.")).toBeVisible();
    await expect(details.getByText(`Request timeout (s): 1 → ${original.settings.timeout_seconds}`)).toBeVisible();
    await expect(details.getByRole("link", { name: "Open request trace" })).toHaveCount(0);
    expect((await auditor.request.get(`/api/v1/admin/traces/${recoveredId}`)).status()).toBe(403);
    await auditor.screenshot({ path: `${OUT}/j3-auditor-restore-details.png`, fullPage: true });

    // The administrator's link goes to the separate restore request, not the employee execution.
    await page.goto("/admin/audit?action=config.restored");
    await page.getByRole("row").filter({ hasText: `Runtime configuration · v${restored.version}` }).getByRole("button", { name: "View details" }).click();
    await page.getByRole("link", { name: "Open request trace" }).click();
    await expect(page.getByRole("heading", { name: "Successful request" })).toBeVisible();
    await expect(page).not.toHaveURL(new RegExp(recoveredId));
  } finally {
    const live = await current(page);
    if (faulty && live.id === faulty.id) {
      const rollback = await page.request.post(`${CONFIG}/versions/${original.version}/restore`, {
        headers, data: { change_note: "End the interrupted synthetic recovery drill.", expected_version: live.version },
      });
      expect(rollback.status()).toBe(201);
    }
    await setBundles(page, baseURL, analystAccount, originalBundles);
    await context.close();
  }
});

interface RoleCase {
  name: string;
  bundles: string[];
  links: string[];
  hiddenControls: { page: string; buttons: string[] };
  allowed: Record<string, number>;
}

/** One read per permission family. Each role's expected status is the server's authoritative answer. */
const probeUrls = (): Record<string, string> => ({
  prompts: "/api/v1/admin/prompts",
  config: CONFIG,
  traces: `/api/v1/admin/traces?start=${encodeURIComponent(new Date(Date.now() - 60_000).toISOString())}&end=${encodeURIComponent(new Date().toISOString())}&limit=1`,
  audit: "/api/v1/admin/audit-events?limit=1",
  users: USERS,
});

const roleCases: RoleCase[] = [
  { name: "no access", bundles: [], links: ["Overview", "Reference Application"], hiddenControls: { page: "/admin", buttons: [] },
    allowed: { prompts: 403, config: 403, traces: 403, audit: 403, users: 403 } },
  { name: "support analyst", bundles: ["support_analyst"], links: ["Overview", "Prompt Management", "Runtime Configuration", "Observability", "Reference Application"],
    hiddenControls: { page: "/admin/prompts", buttons: ["New prompt"] },
    allowed: { prompts: 200, config: 200, traces: 200, audit: 403, users: 403 } },
  { name: "prompt manager", bundles: ["prompt_manager"], links: ["Overview", "Prompt Management", "Playground", "Runtime Configuration", "Observability", "Reference Application"],
    hiddenControls: { page: "/admin/configuration", buttons: ["Edit settings"] },
    allowed: { prompts: 200, config: 200, traces: 200, audit: 403, users: 403 } },
  { name: "auditor", bundles: ["auditor"], links: ["Overview", "Prompt Management", "Runtime Configuration", "Reference Application", "Change History"],
    hiddenControls: { page: "/admin/prompts", buttons: ["New prompt"] },
    allowed: { prompts: 200, config: 200, traces: 403, audit: 200, users: 403 } },
];

test("J4: each role sees and can do only what its permissions allow, sessions end cleanly, and the last administrator is protected", async ({
  page, browser, baseURL,
}) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  const analyst = credentials("ANALYST");
  const adminCredentials = credentials("ADMIN");
  await signIn(page, adminCredentials);
  const accounts = await listAccounts(page);
  const analystAccount = accounts.find(({ username }) => username === analyst[0]);
  const adminAccount = accounts.find(({ username }) => username === adminCredentials[0]);
  if (!analystAccount || !adminAccount) throw new Error("The synthetic accounts are missing.");
  const originalBundles = analystAccount.bundles;
  const demoted: Account[] = [];
  try {
    for (const role of roleCases) {
      await setBundles(page, baseURL, analystAccount, role.bundles);
      const roleContext = await browser.newContext({ baseURL });
      const view = await roleContext.newPage();
      await signIn(view, analyst);
      const csrf = await csrfHeaders(view, baseURL);
      expect(await navigationLinks(view)).toEqual(role.links);
      await expect(view.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
      await view.goto(role.hiddenControls.page);
      await view.getByRole("button", { name: "Sign out" }).waitFor();
      for (const button of role.hiddenControls.buttons) await expect(view.getByRole("button", { name: button })).toHaveCount(0);

      // Direct links to sections outside the role are refused in the UI, and the API refuses the data.
      const slugs: Record<string, string> = { "Prompt Management": "prompts", Playground: "playground", "Runtime Configuration": "configuration", Observability: "traces", "Change History": "audit", "Access Management": "users" };
      for (const [label, slug] of Object.entries(slugs)) {
        if (role.links.includes(label)) continue;
        await view.goto(`/admin/${slug}`);
        await expect(view.getByRole("heading", { name: "Access not available" })).toBeVisible();
      }
      const urls = probeUrls();
      for (const [probe, expected] of Object.entries(role.allowed)) {
        expect((await view.request.get(urls[probe] ?? "")).status(), `${role.name} GET ${probe}`).toBe(expected);
      }
      // No role here holds config:write, so the server must refuse a write whatever the UI shows.
      const live = await current(page);
      const write = await view.request.post(CONFIG, { headers: csrf, data: { settings: live.settings, change_note: "Denied by role.", expected_version: live.version } });
      expect(write.status(), `${role.name} POST configuration`).toBe(403);
      const assign = await view.request.put(`${USERS}/${analystAccount.id}/bundles`, { headers: csrf, data: { bundles: ["administrator"] } });
      expect(assign.status(), `${role.name} PUT bundles`).toBe(403);
      if (!role.bundles.includes("prompt_manager")) {
        const playground = await view.request.post("/api/v1/admin/playground", { headers: csrf, data: { prompt_key: KEY, prompt_version: 1, message: "Denied by role." } });
        expect(playground.status(), `${role.name} POST playground`).toBe(403);
      }
      await view.screenshot({ path: `${OUT}/j4-role-${role.name.replaceAll(" ", "-")}.png` });

      if (role.name === "support analyst") {
        // The session ends elsewhere; the next request asks for a new sign-in and says why.
        await view.goto("/admin/traces");
        await expect(view.getByRole("heading", { name: "Observability", exact: true })).toBeVisible();
        await expect(view.getByText(/examined executions/)).toBeVisible();
        expect((await view.request.post("/api/v1/auth/logout", { headers: csrf })).status()).toBe(204);
        await view.getByRole("button", { name: "Refresh" }).click();
        await expect(view.getByRole("heading", { name: "Sign in" })).toBeVisible();
        await expect(view.getByText("Your session has ended")).toBeVisible();
        await view.screenshot({ path: `${OUT}/j4-session-ended.png` });
      }
      await roleContext.close();
    }

    // The administrator sees everything, and cannot remove the last administrator.
    expect(await navigationLinks(page)).toEqual(["Overview", "Prompt Management", "Playground", "Runtime Configuration", "Observability", "Reference Application", "Change History", "Access Management"]);
    for (const other of accounts.filter((account) => account.bundles.includes("administrator") && account.id !== adminAccount.id)) {
      await setBundles(page, baseURL, other, other.bundles.filter((bundle) => bundle !== "administrator"));
      demoted.push(other);
    }
    await page.goto("/admin/users");
    await page.getByRole("row").filter({ hasText: adminAccount.username }).getByRole("button", { name: /Edit access for/ }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText(/You are editing your own account/)).toBeVisible();
    await dialog.getByRole("checkbox", { name: /Administrator/ }).uncheck();
    await expect(dialog.getByText(/After saving: 0 permissions/)).toBeVisible();
    await dialog.getByRole("button", { name: "Save access" }).click();
    await expect(dialog.getByRole("alert")).toContainText(/no administrator/i);
    await page.screenshot({ path: `${OUT}/j4-last-admin-protected.png` });
    await dialog.getByRole("button", { name: "Cancel" }).click();
    expect((await listAccounts(page)).find(({ id }) => id === adminAccount.id)?.bundles).toContain("administrator");
  } finally {
    for (const account of demoted) await setBundles(page, baseURL, account, account.bundles);
    await setBundles(page, baseURL, analystAccount, originalBundles);
  }
});
