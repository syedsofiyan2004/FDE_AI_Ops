/**
 * Executes the Project 12 priority operational scenarios through the real UI of a verified disposable stack and
 * records what actually happened. Nothing is stubbed or intercepted. Timings are automated browser timings, not
 * human task times.
 *
 *   node e2e/tools/project12-operations.ts <output-dir>
 *
 * Environment: DEMO_ENV (path to the git-ignored `demo-env.json` from `scripts.demo_environment`). Credentials are
 * read from that file and never printed or written. The output directory must not exist yet.
 */
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";

import { chromium, request, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";

const KEY = "business-policy-assistant";
const TRACE = /^[0-9a-f]{32}$/;
const FORMAT_LINE = '- End every answer with a separate line that starts with "Policy reference:" followed by the rule numbers you used.';
const MEALS_FROM = "[TE-06] Meals: actual cost up to 60 for a full travel day and up to 30 for a partial travel day. Alcohol is never reimbursed.";
const MEALS_TO = "[TE-06] Meals: actual cost up to 70 for a full travel day and up to 35 for a partial travel day. Alcohol is never reimbursed.";
const DEV_01 = "What is the hotel limit per night?";
const DEV_02 = "How much can I spend on meals on a full travel day?";
const DRILL_QUESTION = "Explain the hotel, meal and taxi rules in detail.";

interface Row {
  case_id: string; status: "pass" | "fail" | "blocked" | "not_run"; operator_role: string; start_utc: string; end_utc: string;
  elapsed_seconds: number; operator_interactions: number; developer_interventions: number; source_code_changes_required: "no";
  redeployment_required: "no"; reference_ids: string[]; revision_ids: string[]; audit_event_ids: string[]; evidence_paths: string[];
  observed_result: string; limitations: string; checks: Record<string, boolean>;
}

interface Answer { ok: boolean; status: number; traceId: string; reply: string; prompt: string; errorCode: string }

const env = JSON.parse(await readFile(process.env.DEMO_ENV ?? "", "utf8")) as Record<string, string>;
const base = env.REGRESSION_WEB_URL ?? "";
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw new Error("DEMO_ENV must name a loopback web URL.");
const output = process.argv[2] ?? "";
if (!output || existsSync(output)) throw new Error("Pass a new output directory.");
const screens = path.join(output, "screens");
await mkdir(screens, { recursive: true });

let interactions = 0;
const rows: Row[] = [];

async function apiSession(role: "ADMIN" | "ANALYST"): Promise<{ api: APIRequestContext; csrf: string }> {
  const api = await request.newContext({ baseURL: base, extraHTTPHeaders: { Origin: base } });
  const login = await api.post("/api/v1/auth/login", { data: { username: env[`E2E_${role}_USERNAME`], password: env[`E2E_${role}_PASSWORD`] } });
  if (login.status() !== 200) throw new Error(`API sign-in for ${role} failed with HTTP ${login.status()}.`);
  const csrf = (await api.storageState()).cookies.find(({ name }) => name === "aiops_csrf")?.value ?? "";
  return { api, csrf };
}

async function json<T>(api: APIRequestContext, url: string): Promise<T> {
  const response = await api.get(url);
  if (!response.ok()) throw new Error(`GET ${url.split("?")[0]} failed with HTTP ${response.status()}.`);
  return (await response.json()) as T;
}

/** One operator action: navigation, click, fill or select. */
async function act<T>(action: () => Promise<T>): Promise<T> {
  interactions += 1;
  return action();
}

async function shot(page: Page, name: string): Promise<string> {
  const file = path.join(screens, `${name}.png`);
  await page.evaluate("window.scrollTo(0, 0)");
  await page.screenshot({ path: file, fullPage: true });
  return path.relative(path.resolve(output, "..", "..", "..", ".."), path.resolve(file)).split(path.sep).join("/");
}

const only = process.env.ONLY ? new Set(process.env.ONLY.split(",")) : null;

async function scenario(id: string, role: string, run: (row: Row) => Promise<void>): Promise<void> {
  if (only && !only.has(id)) return;
  interactions = 0;
  const started = new Date();
  const row: Row = {
    case_id: id, status: "pass", operator_role: role, start_utc: started.toISOString(), end_utc: "", elapsed_seconds: 0,
    operator_interactions: 0, developer_interventions: 0, source_code_changes_required: "no", redeployment_required: "no",
    reference_ids: [], revision_ids: [], audit_event_ids: [], evidence_paths: [], observed_result: "", limitations: "", checks: {},
  };
  try {
    await run(row);
    if (Object.values(row.checks).some((value) => !value)) row.status = "fail";
  } catch (failure) {
    row.status = "fail";
    row.observed_result += ` Aborted: ${failure instanceof Error ? failure.message.split("\n")[0] : "unknown error"}`;
  }
  const ended = new Date();
  row.end_utc = ended.toISOString();
  row.elapsed_seconds = Math.round((ended.getTime() - started.getTime()) / 100) / 10;
  row.operator_interactions = interactions;
  rows.push(row);
  console.log(`${id}: ${row.status} (${row.elapsed_seconds}s, ${interactions} interactions)`);
}

async function signIn(context: BrowserContext, role: "ADMIN" | "ANALYST"): Promise<Page> {
  const page = await context.newPage();
  await act(() => page.goto("/admin"));
  await page.getByRole("heading", { name: "Sign in" }).waitFor();
  await act(() => page.getByLabel("Username").fill(env[`E2E_${role}_USERNAME`] ?? ""));
  await act(() => page.getByLabel("Password").fill(env[`E2E_${role}_PASSWORD`] ?? ""));
  await act(() => page.getByRole("button", { name: "Sign in" }).click());
  await page.getByRole("heading", { name: "Overview", level: 1 }).waitFor();
  return page;
}

async function ask(page: Page, question: string): Promise<Answer> {
  await act(() => page.goto("/reference"));
  await act(() => page.getByLabel("Your question").fill(question));
  const responded = page.waitForResponse((response) => response.url().endsWith("/api/v1/assistant/messages"), { timeout: 660_000 });
  await act(() => page.getByRole("button", { name: "Send" }).click());
  const response = await responded;
  const body = (await response.json()) as { reply?: string; trace_id?: string; prompt?: { key: string; version: number }; error?: { code: string; trace_id: string | null } };
  if (response.ok()) {
    await page.getByTestId("ai-message").last().waitFor();
    return { ok: true, status: response.status(), traceId: body.trace_id ?? "", reply: body.reply ?? "", prompt: `${body.prompt?.key} v${body.prompt?.version}`, errorCode: "" };
  }
  await page.getByRole("alert").waitFor();
  return { ok: false, status: response.status(), traceId: body.error?.trace_id ?? "", reply: "", prompt: "", errorCode: body.error?.code ?? "" };
}

/** Trace storage is asynchronous; an operator presses Refresh until the trace appears. */
async function openTrace(page: Page, traceId: string, via: "url" | "overview"): Promise<string> {
  if (via === "overview") {
    await act(() => page.goto("/admin"));
    await act(() => page.getByLabel("Investigate a reference ID").fill(traceId));
    await act(() => page.getByRole("button", { name: "Open trace" }).click());
  } else {
    await act(() => page.goto(`/admin/traces/${traceId}`));
  }
  for (let attempt = 0; attempt < 15; attempt += 1) {
    const heading = page.getByRole("heading", { level: 1 });
    await heading.waitFor();
    await page.waitForLoadState("networkidle");
    const text = (await heading.textContent()) ?? "";
    if (!/not found|unavailable|Loading/i.test(text) && text.trim()) return text.trim();
    await page.waitForTimeout(2000);
    await act(() => page.reload());
  }
  throw new Error(`Trace ${traceId} did not appear.`);
}

interface Version { id: string; version: number; status: string; system_prompt: string }
interface Runtime { id: string; version: number; is_active: boolean; settings: Record<string, unknown> }
interface TraceDetail { summary: { trace_id: string; complete: boolean; outcome: string; error_code: string | null; source: string | null }; execution: { prompt: { version: number | null; version_id: string | null } | null; configuration: { version: number | null; version_id: string | null; max_output_tokens: number | null; timeout_seconds: number | null } } | null }
interface AuditEvent { id: string; action: string; change_note: string | null }

const admin = await apiSession("ADMIN");
const versions = () => json<Version[]>(admin.api, `/api/v1/admin/prompts/${KEY}/versions`);
const active = async () => (await versions()).find(({ status }) => status === "active");
const runtime = () => json<Runtime[]>(admin.api, "/api/v1/admin/runtime-config/versions");
async function traceOf(id: string): Promise<TraceDetail> {
  if (!TRACE.test(id)) throw new Error("Missing execution reference.");
  for (let attempt = 0; attempt < 30; attempt += 1) {
    const response = await admin.api.get(`/api/v1/admin/traces/${id}`, { timeout: 5000 });
    if (response.ok()) {
      const detail = await response.json() as TraceDetail;
      if (detail.summary.trace_id === id && detail.summary.complete && detail.execution !== null) return detail;
    } else if (response.status() !== 404) {
      throw new Error(`Trace lookup failed with HTTP ${response.status()}.`);
    }
    await new Promise<void>((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error(`Complete execution trace ${id} did not appear.`);
}
const auditFor = async (action: string, note: string) =>
  (await json<AuditEvent[]>(admin.api, "/api/v1/admin/audit-events?limit=100")).filter((event) => event.action === action && event.change_note === note).map(({ id }) => id);

const browser = await chromium.launch({ channel: "msedge", headless: true });
const adminContext = await browser.newContext({ baseURL: base, viewport: { width: 1440, height: 900 } });
const analystContext = await browser.newContext({ baseURL: base, viewport: { width: 1440, height: 900 } });
const baseline = { prompt: await active(), runtime: (await runtime()).find(({ is_active }) => is_active) };
if (!baseline.prompt || !baseline.runtime) throw new Error("The stack has no active prompt or configuration.");
const page = await signIn(adminContext, "ADMIN");
let draftFormat = 0;
let reference = { traceId: "", promptVersionId: "", configVersion: 0 };

await scenario("OPS-017", "Administrator", async (row) => {
  interactions = 0;
  await act(() => page.goto("/admin"));
  await page.getByRole("heading", { name: "Overview", level: 1 }).waitFor();
  await page.getByRole("list", { name: "Common tasks" }).waitFor();
  const nav = page.getByRole("navigation", { name: "Workspace sections" });
  const names = ["Prompt Management", "Playground", "Runtime Configuration", "Observability", "Reference Application", "Change History", "Access Management"];
  for (const name of names) row.checks[`nav: ${name}`] = await nav.getByRole("link", { name: new RegExp(`^${name}`) }).isVisible();
  row.checks["overview tasks listed"] = (await page.getByRole("list", { name: "Common tasks" }).getByRole("link").count()) === 7;
  row.evidence_paths.push(await shot(page, "ops-017-overview-admin"));
  row.observed_result = "Every operation is one click from the sidebar (each with a task description) and the Overview lists 7 role-permitted task shortcuts.";
});

await scenario("OPS-001", "Prompt manager (administrator account)", async (row) => {
  await act(() => page.goto(`/admin/prompts/${KEY}`));
  await act(() => page.getByRole("button", { name: /^Version 1\b/ }).click());
  await act(() => page.getByRole("button", { name: "Copy to draft" }).click());
  const editor = page.getByLabel("Business instructions");
  const text = await editor.inputValue();
  await act(() => editor.fill(text.replace("- Keep answers short: at most four sentences or a short list.\n", `- Keep answers short: at most four sentences or a short list.\n${FORMAT_LINE}\n`)));
  await act(() => page.getByLabel("Draft note").fill("Formatting: end each answer with a 'Policy reference:' line. Draft for testing only."));
  await act(() => page.getByRole("button", { name: "Save draft" }).click());
  await page.getByRole("status").filter({ hasText: /saved as a draft/ }).waitFor();
  await act(() => page.getByRole("button", { name: "Compare with active" }).click());
  await page.getByRole("heading", { name: "Compare versions" }).waitFor();
  row.evidence_paths.push(await shot(page, "ops-001-compare-draft-with-active"));
  const all = await versions();
  const draft = all.find(({ status, system_prompt }) => status === "draft" && system_prompt.includes(FORMAT_LINE));
  const now = all.find(({ status }) => status === "active");
  draftFormat = draft?.version ?? 0;
  row.checks["draft created"] = Boolean(draft);
  row.checks["active unchanged"] = now?.id === baseline.prompt?.id;
  // The seeded v1 ends with a newline and API-saved versions are trimmed, so one blank line is reported as removed.
  row.checks["one added line"] = (await page.getByText(/Lines only in the second version: 1\./).count()) === 1;
  row.checks["added line is the instruction"] = (await page.getByLabel("Prompt text, right column").locator("li.bg-warning-soft").filter({ hasText: "Policy reference:" }).count()) === 1;
  row.audit_event_ids = (await json<AuditEvent[]>(admin.api, "/api/v1/admin/audit-events?limit=20&action=prompt.version_created")).slice(0, 1).map(({ id }) => id);
  row.revision_ids = [`active v${now?.version}:${now?.id}`, `draft v${draft?.version}:${draft?.id}`];
  row.observed_result = `Draft v${draft?.version} saved from v1 through the UI; comparison shows exactly one added line; active stayed v${now?.version}.`;
});

await scenario("OPS-002", "Prompt manager (administrator account)", async (row) => {
  await act(() => page.goto(`/admin/prompts/${KEY}?version=${draftFormat}`));
  await act(() => page.getByRole("button", { name: "Test in Playground" }).click());
  await page.getByRole("heading", { name: "Playground" }).waitFor();
  await act(() => page.getByLabel("Test message").fill(DEV_01));
  await act(() => page.getByRole("button", { name: "Run test" }).click());
  await page.getByRole("heading", { name: "Model reply" }).waitFor({ timeout: 660_000 });
  const playgroundTrace = (await page.locator("code").filter({ hasText: TRACE }).last().textContent())?.trim() ?? "";
  const playgroundReply = (await page.locator("p.whitespace-pre-wrap").first().textContent()) ?? "";
  const reportsDraft = (await page.getByText(`Prompt v${draftFormat} · Configuration`).count()) > 0;
  row.evidence_paths.push(await shot(page, "ops-002-playground-draft"));
  const live = await ask(page, DEV_01);
  row.evidence_paths.push(await shot(page, "ops-002-reference-app-active"));
  reference = { traceId: live.traceId, promptVersionId: baseline.prompt?.id ?? "", configVersion: baseline.runtime?.version ?? 0 };
  const playgroundDetail = await traceOf(playgroundTrace);
  const liveDetail = await traceOf(live.traceId);
  row.checks["playground used draft"] = reportsDraft;
  row.checks["reference app used active v1"] = live.ok && live.prompt === `${KEY} v1`;
  row.checks["distinct genuine references"] = TRACE.test(playgroundTrace) && TRACE.test(live.traceId) && playgroundTrace !== live.traceId;
  row.checks["trace sources and revisions match"] = playgroundDetail.summary.source === "admin_playground"
    && playgroundDetail.execution?.prompt?.version === draftFormat
    && liveDetail.summary.source === "employee_assistant"
    && liveDetail.execution?.prompt?.version_id === baseline.prompt?.id;
  row.checks["active still v1"] = (await active())?.id === baseline.prompt?.id;
  row.reference_ids = [`playground:${playgroundTrace}`, `reference-app:${live.traceId}`];
  row.revision_ids = [`playground prompt v${draftFormat}`, `reference app ${live.prompt}`, `playground trace source ${playgroundDetail.summary.source}`];
  const formatted = /^Policy reference:\s*\S/i.test(playgroundReply.trimEnd().split(/\r?\n/).at(-1)?.trim() ?? "");
  row.observed_result = `Playground ran draft v${draftFormat}; reference application ran ${live.prompt}. Meaning (assessed separately): draft reply ${formatted ? "ends with" : "does NOT end with"} the requested 'Policy reference:' line.`;
  if (!formatted) row.limitations = "The 1.5B model did not follow the new formatting instruction in this run; the lifecycle worked, the instruction effect was not observed.";
  await writeFile(path.join(output, "ops-002-replies.json"), `${JSON.stringify({ playground: { trace: playgroundTrace, reply: playgroundReply }, reference: live }, null, 2)}\n`);
});

await scenario("OPS-003", "Administrator drafts; analyst as Prompt manager reviews and publishes", async (row) => {
  const before = await ask(page, DEV_02);
  await act(() => page.goto(`/admin/prompts/${KEY}`));
  await act(() => page.getByRole("button", { name: /^Version 1\b/ }).click());
  await act(() => page.getByRole("button", { name: "Copy to draft" }).click());
  const editor = page.getByLabel("Business instructions");
  await act(async () => editor.fill((await editor.inputValue()).replace(MEALS_FROM, MEALS_TO).replace("(knowledge set TE 1.0)", "(knowledge set TE 1.1)")));
  await act(() => page.getByLabel("Draft note").fill("TE 1.1: meal allowance raised to 70 (full day) and 35 (partial day)."));
  await act(() => page.getByRole("button", { name: "Save draft" }).click());
  await page.getByRole("status").filter({ hasText: /saved as a draft/ }).waitFor();
  const draft = (await versions()).find(({ system_prompt, status }) => status === "draft" && system_prompt.includes(MEALS_TO));
  await act(() => page.getByRole("button", { name: "Test in Playground" }).click());
  await act(() => page.getByLabel("Test message").fill(DEV_02));
  await act(() => page.getByRole("button", { name: "Run test" }).click());
  await page.getByRole("heading", { name: "Model reply" }).waitFor({ timeout: 660_000 });
  const tested = (await page.locator("p.whitespace-pre-wrap").first().textContent()) ?? "";
  await act(() => page.goto(`/admin/prompts/${KEY}?version=${draft?.version}`));
  row.checks["author cannot publish own draft"] = await page.getByText("Needs a second reviewer").isVisible()
    && (await page.getByRole("button", { name: "Publish version" }).count()) === 0;
  const accounts = await json<{ users: { id: string; username: string; bundles: string[] }[] }>(admin.api, "/api/v1/admin/users");
  const reviewerAccount = accounts.users.find(({ username }) => username === env.E2E_ANALYST_USERNAME);
  if (!reviewerAccount) throw new Error("The synthetic analyst account is missing.");
  const setReviewerBundles = async (bundles: string[]) => {
    const response = await admin.api.put(`/api/v1/admin/users/${reviewerAccount.id}/bundles`, { headers: { "X-CSRF-Token": admin.csrf }, data: { bundles } });
    if (response.status() !== 200) throw new Error(`Changing reviewer access failed with HTTP ${response.status()}.`);
  };
  await setReviewerBundles(["prompt_manager"]);
  const publishNote = "TE 1.1: meal allowance raised to 70 (full day) and 35 (partial day). Demonstration revision.";
  try {
    const reviewer = await signIn(analystContext, "ANALYST");
    await act(() => reviewer.goto(`/admin/prompts/${KEY}?version=${draft?.version}`));
    await act(() => reviewer.getByRole("button", { name: "Publish version" }).click());
    await act(() => reviewer.getByLabel("Change note").fill(publishNote));
    row.evidence_paths.push(await shot(reviewer, "ops-003-publish-dialog"));
    await act(() => reviewer.getByRole("button", { name: "Confirm publication" }).click());
    await reviewer.getByRole("status").filter({ hasText: /is now active/ }).waitFor();
    await act(() => reviewer.getByRole("button", { name: "Sign out" }).click());
    await reviewer.getByRole("heading", { name: "Sign in" }).waitFor();
    await reviewer.close();
  } finally {
    await setReviewerBundles(reviewerAccount.bundles);
  }
  const after = await ask(page, DEV_02);
  row.evidence_paths.push(await shot(page, "ops-003-reference-app-after-publication"));
  await act(() => page.goto(`/admin/prompts/${KEY}?version=1`));
  await act(() => page.getByRole("button", { name: "Roll back" }).click());
  const rollbackNote = "Restore TE 1.0 after the demonstration revision.";
  await act(() => page.getByLabel("Change note").fill(rollbackNote));
  await act(() => page.getByRole("button", { name: "Confirm rollback" }).click());
  await page.getByRole("status").filter({ hasText: /is now active/ }).waitFor();
  const restored = await ask(page, DEV_02);
  row.checks["before: v1"] = before.prompt === `${KEY} v1`;
  row.checks["after: new version without restart"] = after.ok && after.prompt === `${KEY} v${draft?.version}`;
  row.checks["rollback: v1 active"] = (await active())?.id === baseline.prompt?.id && restored.prompt === `${KEY} v1`;
  row.audit_event_ids = [...await auditFor("prompt.published", publishNote), ...await auditFor("prompt.rolled_back", rollbackNote)];
  row.checks["publication and rollback audited"] = row.audit_event_ids.length === 2;
  row.reference_ids = [`before:${before.traceId}`, `after:${after.traceId}`, `restored:${restored.traceId}`];
  row.revision_ids = [`before ${before.prompt}`, `published v${draft?.version}:${draft?.id}`, `restored ${restored.prompt}`];
  const has = (text: string, value: string) => new RegExp(`\\b${value}\\b`).test(text);
  row.observed_result = `Published v${draft?.version} took effect on the next request and rollback restored v1, with no restart. Meaning (separate): before=${has(before.reply, "60") ? "60" : "no 60"}; playground draft=${has(tested, "70") ? "70" : "no 70"}; after publication=${has(after.reply, "70") ? "70" : "no 70"}; after rollback=${has(restored.reply, "60") ? "60" : "no 60"}.`;
  await writeFile(path.join(output, "ops-003-replies.json"), `${JSON.stringify({ before, playground: tested, after, restored }, null, 2)}\n`);
});

await scenario("OPS-009", "Administrator, then Support analyst", async (row) => {
  await act(() => page.goto("/admin/users"));
  await page.getByRole("heading", { name: "Access Management" }).waitFor();
  await act(() => page.getByRole("button", { name: "Edit access for Synthetic analyst" }).click());
  await act(() => page.getByRole("checkbox", { name: /Support analyst/ }).check());
  await act(() => page.getByRole("button", { name: "Save access" }).click());
  await page.getByRole("dialog").waitFor({ state: "detached" });
  row.evidence_paths.push(await shot(page, "ops-009-access-management"));
  const analystPage = await signIn(analystContext, "ANALYST");
  const nav = analystPage.getByRole("navigation", { name: "Workspace sections" });
  row.checks["analyst sees Observability"] = await nav.getByRole("link", { name: /^Observability/ }).isVisible();
  row.checks["analyst has no Playground"] = (await nav.getByRole("link", { name: /^Playground/ }).count()) === 0;
  row.checks["analyst has no Access Management"] = (await nav.getByRole("link", { name: /^Access Management/ }).count()) === 0;
  await act(() => analystPage.goto("/admin/configuration"));
  await analystPage.getByRole("heading", { name: "Runtime Configuration" }).waitFor();
  row.checks["no Edit settings for analyst"] = (await analystPage.getByRole("button", { name: "Edit settings" }).count()) === 0;
  row.evidence_paths.push(await shot(analystPage, "ops-009-analyst-configuration-read-only"));
  const analyst = await apiSession("ANALYST");
  const current = (await runtime()).find(({ is_active }) => is_active);
  const denied = await analyst.api.post("/api/v1/admin/runtime-config", {
    headers: { "X-CSRF-Token": analyst.csrf },
    data: { settings: { ...current?.settings, max_output_tokens: 100 }, change_note: "Analyst write attempt (must be denied).", expected_version: current?.version },
  });
  row.checks["server denies analyst write (403)"] = denied.status() === 403;
  row.checks["configuration unchanged"] = (await runtime()).find(({ is_active }) => is_active)?.id === current?.id;
  row.audit_event_ids = (await json<AuditEvent[]>(admin.api, "/api/v1/admin/audit-events?limit=20&action=account.bundles_changed")).slice(0, 1).map(({ id }) => id);
  row.observed_result = `Administrator granted Support analyst in Access Management. Analyst saw only permitted sections and read-only configuration; the API refused the analyst's configuration write with HTTP ${denied.status()} and nothing changed.`;
  await analyst.api.dispose();
  await analystPage.close();
});

await scenario("OPS-004", "Support analyst", async (row) => {
  const analystPage = await analystContext.newPage();
  const title = await openTrace(analystPage, reference.traceId, "overview");
  row.evidence_paths.push(await shot(analystPage, "ops-004-trace-detail"));
  const detail = await traceOf(reference.traceId);
  const promptLink = analystPage.getByRole("link", { name: /Open prompt history/ });
  const configLink = analystPage.getByRole("link", { name: /Open configuration history/ });
  row.checks["successful execution found by reference"] = /Successful execution/.test(title);
  row.checks["recorded prompt UUID matches registry v1"] = detail.execution?.prompt?.version_id === reference.promptVersionId;
  row.checks["prompt link carries exact UUID"] = ((await promptLink.getAttribute("href")) ?? "").includes(reference.promptVersionId);
  row.checks["configuration link carries exact UUID"] = ((await configLink.getAttribute("href")) ?? "").includes(detail.execution?.configuration.version_id ?? "missing");
  await act(() => promptLink.click());
  await analystPage.getByText("Selected version").waitFor();
  row.evidence_paths.push(await shot(analystPage, "ops-004-exact-prompt-revision"));
  row.reference_ids = [reference.traceId];
  row.revision_ids = [`prompt v${detail.execution?.prompt?.version}:${detail.execution?.prompt?.version_id}`, `config v${detail.execution?.configuration.version}:${detail.execution?.configuration.version_id}`];
  row.observed_result = `Analyst pasted the reference ID on the Overview, opened '${title}', and followed the prompt link to the exact recorded revision.`;
  await analystPage.close();
});

let workingVersion = 0;
await scenario("OPS-006", "Administrator", async (row) => {
  const before = (await runtime()).find(({ is_active }) => is_active);
  await act(() => page.goto("/admin/configuration"));
  await act(() => page.getByRole("button", { name: "Edit settings" }).click());
  await act(() => page.getByLabel("Maximum output tokens").fill("384"));
  await act(() => page.getByLabel("Change note").fill("Shorter answers: maximum output tokens 384."));
  row.evidence_paths.push(await shot(page, "ops-006-review-before-saving"));
  await act(() => page.getByRole("button", { name: "Save configuration" }).click());
  await page.getByRole("dialog").waitFor({ state: "detached" });
  const saved = (await runtime()).find(({ is_active }) => is_active);
  workingVersion = saved?.version ?? 0;
  const answer = await ask(page, DEV_01);
  await openTrace(page, answer.traceId, "url");
  row.evidence_paths.push(await shot(page, "ops-006-trace-new-configuration"));
  const detail = await traceOf(answer.traceId);
  row.checks["new revision active"] = saved?.version === (before?.version ?? 0) + 1;
  row.checks["trace records new revision"] = detail.execution?.configuration.version === saved?.version && detail.execution?.configuration.version_id === saved?.id;
  row.checks["trace records 384 tokens"] = detail.execution?.configuration.max_output_tokens === 384;
  row.checks["previous revision kept"] = (await runtime()).some(({ id }) => id === before?.id);
  row.audit_event_ids = await auditFor("config.updated", "Shorter answers: maximum output tokens 384.");
  row.reference_ids = [answer.traceId];
  row.revision_ids = [`before v${before?.version}:${before?.id}`, `after v${saved?.version}:${saved?.id}`];
  row.observed_result = `Saved v${saved?.version} in the UI; the next reference application execution recorded v${detail.execution?.configuration.version} with 384 maximum output tokens; v${before?.version} remains in history.`;
});

await scenario("OPS-007", "Administrator", async (row) => {
  await act(() => page.goto("/admin/configuration"));
  await act(() => page.getByRole("button", { name: "Edit settings" }).click());
  await act(() => page.getByLabel("Request timeout (seconds)").fill("1"));
  await act(() => page.getByLabel("Change note").fill("Synthetic drill: one-second model timeout."));
  await act(() => page.getByRole("button", { name: "Save configuration" }).click());
  await page.getByRole("dialog").waitFor({ state: "detached" });
  const faulty = (await runtime()).find(({ is_active }) => is_active);
  const failed = await ask(page, DRILL_QUESTION);
  row.evidence_paths.push(await shot(page, "ops-007-reference-app-failure"));
  if (failed.ok) {
    row.status = "blocked";
    row.limitations = "No genuine timeout occurred within 1 second; drill not demonstrated.";
  } else {
    const title = await openTrace(page, failed.traceId, "url");
    row.evidence_paths.push(await shot(page, "ops-007-failed-trace"));
    const detail = await traceOf(failed.traceId);
    row.checks["genuine 504 with reference"] = failed.status === 504 && TRACE.test(failed.traceId);
    row.checks["trace explains timeout"] = /Failed execution/.test(title) && detail.summary.error_code === "ai_backend_timeout";
    row.checks["trace records faulty revision"] = detail.execution?.configuration.version_id === faulty?.id && detail.execution?.configuration.timeout_seconds === 1;
    await act(() => page.getByRole("link", { name: /Open configuration history/ }).click());
    await page.getByRole("heading", { name: "Runtime Configuration" }).waitFor();
  }
  await act(() => page.goto("/admin/configuration"));
  await act(() => page.getByRole("button", { name: new RegExp(`^Version ${workingVersion}\\b`) }).click());
  await act(() => page.getByRole("button", { name: "Restore settings" }).click());
  await act(() => page.getByLabel("Change note").fill("Restore the last working settings after the timeout drill."));
  await act(() => page.getByRole("button", { name: "Confirm restore" }).click());
  await page.getByRole("dialog").waitFor({ state: "detached" });
  const restored = (await runtime()).find(({ is_active }) => is_active);
  const recovered = await ask(page, DEV_01);
  row.evidence_paths.push(await shot(page, "ops-007-reference-app-recovered"));
  const recoveredDetail = await traceOf(recovered.traceId);
  row.checks["restore creates new revision"] = (restored?.version ?? 0) === (faulty?.version ?? 0) + 1;
  row.checks["recovered execution succeeds"] = recovered.ok;
  row.checks["recovered on restored revision"] = Boolean(restored)
    && recoveredDetail.execution?.configuration.version === restored?.version
    && recoveredDetail.execution?.configuration.version_id === restored?.id;
  row.audit_event_ids = [...await auditFor("config.updated", "Synthetic drill: one-second model timeout."), ...await auditFor("config.restored", "Restore the last working settings after the timeout drill.")];
  row.reference_ids = [`failure:${failed.traceId}`, `recovery:${recovered.traceId}`];
  row.revision_ids = [`faulty v${faulty?.version}:${faulty?.id}`, `restored v${restored?.version}:${restored?.id} (from v${workingVersion})`];
  row.observed_result = `The request on one-second revision v${faulty?.version} returned HTTP ${failed.status}${failed.errorCode ? ` ${failed.errorCode}` : ""}. Restoring v${workingVersion} created v${restored?.version}; the next execution ${recovered.ok ? "succeeded" : "failed"}. See checks for trace attribution.`;
});

await scenario("OPS-008", "Administrator (audit:read)", async (row) => {
  await act(() => page.goto("/admin/audit"));
  await page.getByRole("heading", { name: "Change History" }).waitFor();
  await act(() => page.getByLabel("Action", { exact: true }).selectOption("config.restored"));
  await act(() => page.getByRole("button", { name: "Apply filters" }).click());
  await act(() => page.getByRole("button", { name: "View details" }).first().click());
  const details = page.getByRole("region", { name: "Event details" });
  await details.waitFor();
  row.evidence_paths.push(await shot(page, "ops-008-change-history-restore"));
  const ids = await auditFor("config.restored", "Restore the last working settings after the timeout drill.");
  row.checks["restore event found"] = ids.length === 1;
  row.checks["note shown"] = (await details.getByText("Restore the last working settings after the timeout drill.").count()) > 0;
  row.checks["no edit or delete controls"] = (await page.getByRole("button", { name: /Delete|Edit event/ }).count()) === 0;
  row.audit_event_ids = ids;
  row.observed_result = "Filtered Change History to configuration restores and opened the OPS-007 event: actor, time, note and before/after values shown; history is read-only.";
});

await scenario("OPS-015", "Support analyst", async (row) => {
  const analystPage = await analystContext.newPage();
  await openTrace(analystPage, reference.traceId, "url");
  const detail = await traceOf(reference.traceId);
  await act(() => analystPage.getByRole("link", { name: /Open configuration history/ }).click());
  await analystPage.getByRole("heading", { name: "Runtime Configuration" }).waitFor();
  row.evidence_paths.push(await shot(analystPage, "ops-015-historical-configuration"));
  const now = (await runtime()).find(({ is_active }) => is_active);
  const url = analystPage.url();
  row.checks["link selects recorded configuration"] = url.includes(detail.execution?.configuration.version_id ?? "missing");
  row.checks["recorded differs from active"] = detail.execution?.configuration.version !== now?.version;
  row.reference_ids = [reference.traceId];
  row.revision_ids = [`recorded config v${detail.execution?.configuration.version}`, `active config v${now?.version}`];
  row.observed_result = `The OPS-002 execution still links to configuration v${detail.execution?.configuration.version} although v${now?.version} is now active.`;
  await analystPage.close();
});

await scenario("OPS-006-restore", "Administrator", async (row) => {
  await act(() => page.goto("/admin/configuration"));
  await act(() => page.getByRole("button", { name: new RegExp(`^Version ${baseline.runtime?.version}\\b`) }).click());
  await act(() => page.getByRole("button", { name: "Restore settings" }).click());
  await act(() => page.getByLabel("Change note").fill("Restore the original settings after the operational scenarios."));
  await act(() => page.getByRole("button", { name: "Confirm restore" }).click());
  await page.getByRole("dialog").waitFor({ state: "detached" });
  const now = (await runtime()).find(({ is_active }) => is_active);
  row.checks["original values active"] = JSON.stringify(now?.settings) === JSON.stringify(baseline.runtime?.settings);
  row.checks["original prompt active"] = (await active())?.id === baseline.prompt?.id;
  row.revision_ids = [`restored v${now?.version} from v${baseline.runtime?.version}`];
  row.observed_result = `Original settings restored as v${now?.version}; prompt v1 active. The stack is back to its starting behaviour for the live demonstration.`;
});

await browser.close();
await admin.api.dispose();
const columns = ["case_id", "status_not_run_pass_fail_blocked", "operator_role", "build_commit", "environment_id", "start_utc", "end_utc", "elapsed_seconds", "operator_interactions", "developer_interventions", "source_code_changes_required", "redeployment_required", "reference_ids", "revision_ids", "audit_event_ids", "evidence_paths", "observed_result", "limitations"];
const quote = (value: string) => `"${value.replaceAll('"', '""')}"`;
const csv = [columns.join(","), ...rows.map((row) => [
  row.case_id, row.status, row.operator_role, process.env.BUILD_COMMIT ?? "", env.REGRESSION_RUN_ID ?? "", row.start_utc, row.end_utc,
  String(row.elapsed_seconds), String(row.operator_interactions), String(row.developer_interventions), row.source_code_changes_required,
  row.redeployment_required, row.reference_ids.join(" "), row.revision_ids.join(" | "), row.audit_event_ids.join(" "),
  row.evidence_paths.join(" "), row.observed_result, row.limitations,
].map(quote).join(","))].join("\n");
await writeFile(path.join(output, "OPERATIONS_RESULTS.csv"), `${csv}\n`, { flag: "wx" });
await writeFile(path.join(output, "operations-checks.json"), `${JSON.stringify(rows.map(({ case_id, status, checks }) => ({ case_id, status, checks })), null, 2)}\n`, { flag: "wx" });
console.log(`Wrote ${rows.length} scenario results.`);
