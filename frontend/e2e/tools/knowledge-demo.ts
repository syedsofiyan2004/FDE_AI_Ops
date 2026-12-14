/**
 * Drives the Knowledge Base demonstration on a running disposable stack through the real UI and
 * captures genuine screenshots. Nothing is intercepted or stubbed: every answer, trace and audit
 * event comes from the stack.
 *
 *   node e2e/tools/knowledge-demo.ts <output-dir>
 *   node e2e/tools/knowledge-demo.ts --baseline-only
 *
 * `--baseline-only` prepares the starting point (revision 1 published, the Policy Assistant bound
 * to it) and stops, so a presenter can run the steps by hand.
 *
 * Environment: DEMO_ENV (the launcher's git-ignored `demo-env.json`), DEMO_ACCOUNTS (the
 * `demo-accounts.json` written by `scripts.demo_accounts`) and optionally BEDROCK_MODEL, an enabled
 * Bedrock target authorized for this knowledge base. Credentials are read from those files and are
 * never printed or written anywhere else.
 */
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium, request, type APIRequestContext, type Browser, type BrowserContext, type Page } from "@playwright/test";

type Role = "ADMIN" | "PROMPT_MANAGER" | "SUPPORT_ANALYST" | "AUDITOR" | "NO_ROLE" | "ANON";
interface Account { role: string; username: string; password: string }
interface Step { step: string; ok: boolean; detail: string }

const BASE_KEY = "business-policies";
const PROMPT_KEY = "business-policy-assistant";
const QUESTION = "What is the meal allowance for a full travel day?";
const CORPUS = path.resolve(import.meta.dirname, "../../../docs/reference-application/knowledge-corpus");
const DOCUMENTS = [
  ["travel-expense-policy", "travel-expense-policy-2026.md", "Travel and Expense Policy", "2026-01-01", 100],
  ["corporate-card-policy", "corporate-card-policy.md", "Corporate Card Policy", "2026-01-01", 100],
  ["procurement-policy", "procurement-policy.md", "Procurement Policy", "2026-01-01", 100],
  ["gifts-hospitality-policy", "gifts-hospitality-policy.md", "Gifts and Hospitality Policy", "2026-01-01", 120],
  ["remote-working-policy", "remote-working-policy.md", "Remote Working Policy", "2026-01-01", 100],
  ["home-office-equipment-policy", "home-office-equipment-policy.md", "Home Office Equipment Policy", "2026-01-01", 100],
  ["regional-travel-addendum", "regional-travel-addendum.md", "Regional Travel Addendum", "2026-01-01", 150],
  ["business-glossary", "business-glossary.md", "Business Terminology Glossary", "2026-01-01", 50],
] as const;
const GROUNDED = [
  "You are the policy assistant for colleagues' travel, expense, purchasing and workplace policy questions.",
  "",
  "How to answer:",
  "- Answer only from the reference excerpts supplied with each question.",
  "- Give the specific limit, condition or exception that applies, in plain language.",
  "- If a question depends on details you do not have, give the rule for each case or ask one short clarifying question.",
  "- You cannot book travel, submit or approve claims, or look up anyone's records. If asked, say so and explain what the policy says the person should do.",
  "- Keep answers short: at most four sentences or a short list.",
].join("\n");

const results: Step[] = [];
const record = (step: string, ok: boolean, detail: string) => {
  results.push({ step, ok, detail });
  console.log(`${ok ? "ok  " : "FAIL"} ${step}: ${detail}`);
};

class Session {
  readonly api: APIRequestContext;

  private constructor(api: APIRequestContext) {
    this.api = api;
  }

  static async open(base: string, username: string, password: string): Promise<Session> {
    const api = await request.newContext({ baseURL: base, extraHTTPHeaders: { Origin: base } });
    const login = await api.post("/api/v1/auth/login", { data: { username, password } });
    if (login.status() !== 200) throw new Error(`Sign-in failed with HTTP ${login.status()}.`);
    return new Session(api);
  }

  async call(method: "GET" | "POST" | "PUT" | "DELETE", route: string, data?: unknown): Promise<{ status: number; body: Record<string, unknown> }> {
    const cookies = (await this.api.storageState()).cookies;
    const csrf = cookies.find((cookie) => cookie.name === "aiops_csrf")?.value ?? "";
    const response = await this.api.fetch(`/api/v1${route}`, {
      method, headers: method === "GET" ? {} : { "X-CSRF-Token": csrf }, ...(data === undefined ? {} : { data }),
    });
    const text = await response.text();
    return { status: response.status(), body: text ? JSON.parse(text) as Record<string, unknown> : {} };
  }

  async ok<T>(method: "GET" | "POST" | "PUT" | "DELETE", route: string, data?: unknown): Promise<T> {
    const { status, body } = await this.call(method, route, data);
    if (status >= 400) throw new Error(`${method} ${route} failed: HTTP ${status} ${JSON.stringify(body.error ?? {})}`);
    return body as T;
  }
}

function errorCode(body: Record<string, unknown>): string {
  const error = body.error as { code?: string } | undefined;
  return error?.code ?? "";
}

async function waitReady(admin: Session): Promise<{ document_key: string; latest: { version: number; state: string } }[]> {
  for (let attempt = 0; attempt < 300; attempt += 1) {
    const documents = await admin.ok<{ document_key: string; latest: { version: number; state: string } }[]>("GET", `/admin/knowledge-bases/${BASE_KEY}/documents`);
    const states = new Set(documents.map((entry) => entry.latest.state));
    if (states.has("failed")) throw new Error("A document failed processing.");
    if (states.size === 1 && states.has("ready")) return documents;
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  throw new Error("Documents were not indexed in time.");
}

async function baseline(admin: Session, reviewer: Session): Promise<void> {
  const bases = await admin.ok<{ key: string }[]>("GET", "/admin/knowledge-bases");
  if (bases.some((entry) => entry.key === BASE_KEY)) {
    const revisions = await admin.ok<{ version: number; status: string }[]>("GET", `/admin/knowledge-bases/${BASE_KEY}/revisions`);
    const reusable = revisions.length === 1 && revisions[0]?.status === "published";
    if (!reusable) throw new Error(`${BASE_KEY} is past the baseline; use a fresh stack.`);
    record("baseline", true, "reused the unchanged baseline from an interrupted run");
    return;
  }
  await admin.ok("POST", "/admin/knowledge-bases", {
    key: BASE_KEY, name: "Business policies", description: "Synthetic business policies used by the Policy Assistant.",
  });
  for (const [key, file, title, effective, precedence] of DOCUMENTS) {
    await admin.ok("POST", `/admin/knowledge-bases/${BASE_KEY}/documents`, {
      document_key: key, title, media_type: "text/markdown", classification: "synthetic", effective_from: effective,
      review_due: null, precedence, content: await readFile(path.join(CORPUS, file), "utf8"), change_note: "Initial synthetic policy set.",
    });
  }
  const documents = await waitReady(admin);
  const revision = await admin.ok<{ version: number }>("POST", `/admin/knowledge-bases/${BASE_KEY}/revisions`, { source_version: null, change_note: "Initial policy set." });
  for (const entry of documents) {
    await admin.ok("PUT", `/admin/knowledge-bases/${BASE_KEY}/revisions/${revision.version}/members/${entry.document_key}`, { document_version: entry.latest.version });
  }
  const detail = await admin.ok<{ duplicate_section_refs: string[]; members: { findings: Record<string, unknown> }[] }>("GET", `/admin/knowledge-bases/${BASE_KEY}/revisions/${revision.version}`);
  const acknowledged = [
    ...(detail.duplicate_section_refs.length ? ["duplicate_section_refs"] : []),
    ...(detail.members.some((member) => "instruction_like" in member.findings) ? ["instruction_like"] : []),
  ];
  const submitted = await admin.ok<{ manifest_sha256: string }>("POST", `/admin/knowledge-bases/${BASE_KEY}/revisions/${revision.version}/submit`, { change_note: "Initial synthetic policy set.", acknowledged_findings: acknowledged });
  await reviewer.ok("POST", `/admin/knowledge-bases/${BASE_KEY}/revisions/${revision.version}/approve`, { manifest_sha256: submitted.manifest_sha256, note: "Reviewed the synthetic policy set.", evidence_trace_ids: [] });
  await reviewer.ok("POST", `/admin/knowledge-bases/${BASE_KEY}/revisions/${revision.version}/publish`, { expected_published_id: null, change_note: "Publish the initial policy set." });
  const created = await admin.ok<{ version: number }>("POST", `/admin/prompts/${PROMPT_KEY}/versions`, {
    system_prompt: GROUNDED, change_note: "Answer from the published business policies.", source_version: null, knowledge: { base_key: BASE_KEY, strategy: "retrieval" },
  });
  const versions = await reviewer.ok<{ id: string; version: number; status: string }[]>("GET", `/admin/prompts/${PROMPT_KEY}/versions`);
  const active = versions.find((entry) => entry.status === "active");
  await reviewer.ok("POST", `/admin/prompts/${PROMPT_KEY}/versions/${created.version}/publish`, { change_note: "Ground the Policy Assistant in the business policies.", expected_active_id: active?.id ?? null });
  record("baseline", true, `knowledge revision ${revision.version} published by the reviewer; prompt v${created.version} bound and published by the reviewer`);
}

async function shot(page: Page, output: string, name: string): Promise<void> {
  await page.evaluate("window.scrollTo(0, 0)");
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(output, `${name}.png`), fullPage: true });
}

async function ask(context: BrowserContext, output: string, name: string, expect: RegExp): Promise<string> {
  const page = await context.newPage();
  try {
    await page.goto("/reference");
    await page.getByRole("heading", { name: "Policy Assistant" }).first().waitFor({ timeout: 30_000 });
    await page.getByLabel("Your question").fill(QUESTION);
    await page.getByRole("button", { name: "Send" }).click();
    const answer = page.getByTestId("ai-message").last();
    await answer.waitFor({ timeout: 300_000 });
    await answer.getByText("Technical details").click();
    await answer.getByTestId("reply-model").waitFor();
    const traceId = (await answer.getByTestId("reply-trace-id").textContent())?.trim() ?? "";
    const text = (await answer.textContent()) ?? "";
    await shot(page, output, name);
    record(name, expect.test(text), `${expect.test(text) ? "matched" : "did not match"} ${expect}; reference ${traceId}`);
    return traceId;
  } finally {
    await page.close();
  }
}

async function openTrace(context: BrowserContext, output: string, name: string, traceId: string): Promise<void> {
  const page = await context.newPage();
  try {
    for (let attempt = 0; attempt < 15; attempt += 1) {
      await page.goto(`/admin/traces/${traceId}`);
      const found = await page.getByRole("heading", { name: /What happened/i }).first().waitFor({ timeout: 8_000 }).then(() => true, () => false);
      if (found) break;
      await page.waitForTimeout(2000);
    }
    await page.waitForLoadState("networkidle");
    await shot(page, output, name);
    record(name, true, `trace ${traceId}`);
  } finally {
    await page.close();
  }
}

async function main(): Promise<void> {
  const [output] = process.argv.slice(2);
  if (!output) throw new Error("Usage: knowledge-demo.ts <output-dir> | --baseline-only");
  const baselineOnly = output === "--baseline-only";
  const env = JSON.parse(await readFile(process.env.DEMO_ENV ?? "", "utf8")) as Record<string, string>;
  const extra = JSON.parse(await readFile(process.env.DEMO_ACCOUNTS ?? "", "utf8")) as Account[];
  const base = env.REGRESSION_WEB_URL ?? "";
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw new Error("DEMO_ENV must name a loopback web URL.");
  const find = (role: string) => {
    const account = extra.find((entry) => entry.role === role);
    if (!account) throw new Error(`demo-accounts.json has no ${role} account.`);
    return account;
  };
  const logins: Record<Exclude<Role, "ANON">, { username: string; password: string }> = {
    ADMIN: { username: env.E2E_ADMIN_USERNAME ?? "", password: env.E2E_ADMIN_PASSWORD ?? "" },
    NO_ROLE: { username: env.E2E_ANALYST_USERNAME ?? "", password: env.E2E_ANALYST_PASSWORD ?? "" },
    PROMPT_MANAGER: find("prompt_manager"),
    SUPPORT_ANALYST: find("support_analyst"),
    AUDITOR: find("auditor"),
  };
  if (!baselineOnly) await mkdir(output, { recursive: true });
  const sessions = new Map<Role, Session>();
  for (const [role, login] of Object.entries(logins) as [Exclude<Role, "ANON">, { username: string; password: string }][]) {
    sessions.set(role, await Session.open(base, login.username, login.password));
  }
  const session = (role: Role) => {
    const value = sessions.get(role);
    if (!value) throw new Error(`No session for ${role}.`);
    return value;
  };
  const admin = session("ADMIN");
  const reviewer = session("PROMPT_MANAGER");
  await baseline(admin, reviewer);
  if (baselineOnly) {
    for (const value of sessions.values()) await value.api.dispose();
    return;
  }

  const browser: Browser = await chromium.launch({ channel: "msedge", headless: true });
  const contexts = new Map<Role, BrowserContext>();
  const contextFor = async (role: Role) => {
    let context = contexts.get(role);
    if (!context) {
      const storageState = role === "ANON" ? undefined : await session(role).api.storageState();
      context = await browser.newContext({ baseURL: base, viewport: { width: 1440, height: 900 }, ...(storageState ? { storageState } : {}) });
      contexts.set(role, context);
    }
    return context;
  };
  const anon = await contextFor("ANON");
  const kbPage = `/admin/knowledge/${BASE_KEY}`;
  try {
    // 1. Knowledge Base list and the live answer from revision 1 (EUR 60).
    {
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto("/admin/knowledge");
      await page.getByRole("heading", { name: "Knowledge Base" }).first().waitFor();
      await page.getByText("Business policies").first().waitFor();
      await shot(page, output, "01-knowledge-base-list");
      record("01-knowledge-base-list", true, "lists the published base");
      await page.close();
    }
    await ask(anon, output, "02-assistant-revision1-eur60", /\b60\b/);

    // 2. Upload the EUR 70 policy as version 2 of the travel document and inspect it.
    {
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto(kbPage);
      await page.getByRole("button", { name: "Upload document" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("File").setInputFiles({
        name: "travel-expense-policy.md", mimeType: "text/markdown",
        buffer: await readFile(path.join(CORPUS, "travel-expense-policy-2027.md")),
      });
      await dialog.getByLabel("Title").fill("Travel and Expense Policy");
      await dialog.getByLabel("Effective from").fill("2027-01-01");
      await dialog.getByLabel(/Change note/).fill("2027 update: full-day meal allowance rises to EUR 70.");
      await dialog.getByRole("checkbox").check();
      await dialog.getByText("Adds version 2 of an existing document.").waitFor();
      await shot(page, output, "03-upload-dialog");
      await dialog.getByRole("button", { name: "Upload" }).click();
      await page.getByRole("heading", { name: /Travel and Expense Policy/ }).getByText("Ready").waitFor({ timeout: 300_000 });
      await page.getByRole("list", { name: "Extracted sections" }).waitFor();
      await shot(page, output, "04-document-inspection");
      record("04-document-inspection", true, "version 2 processed and indexed by the local embedding model");
      await page.getByRole("tab", { name: "Extracted text" }).click();
      await shot(page, output, "05-document-extracted-text");
      await page.close();
    }

    // 3. Draft revision 2 with the new version and submit it.
    let playgroundTrace = "";
    {
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto(kbPage);
      await page.getByRole("button", { name: "New revision" }).click();
      await page.getByRole("dialog").getByRole("button", { name: /Create draft/ }).click();
      await page.getByRole("heading", { name: /Revision 2/ }).waitFor();
      await page.getByLabel("Document", { exact: true }).selectOption("travel-expense-policy");
      await page.getByLabel("Version", { exact: true }).selectOption("2");
      await page.getByRole("button", { name: "Use this version" }).click();
      await page.getByRole("region", { name: "Documents in this revision" }).getByText("v2").waitFor();
      await shot(page, output, "06-revision2-draft");
      await page.getByRole("button", { name: "Submit for review" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("Change note").fill("Apply the 2027 meal allowance.");
      const acknowledge = dialog.getByRole("checkbox");
      if (await acknowledge.count()) await acknowledge.check();
      await dialog.getByRole("button", { name: "Submit for review" }).click();
      await page.getByText("Needs an independent reviewer").waitFor();
      await shot(page, output, "07-revision2-submitted-needs-reviewer");
      record("07-revision2-submitted", true, "the contributor sees no Approve or Publish control");

      // 4. Test the unpublished revision in Playground.
      await page.goto(`/admin/playground?prompt=${PROMPT_KEY}&knowledge=${BASE_KEY}&knowledgeRevision=2`);
      await page.getByLabel("Knowledge revision").waitFor();
      await page.getByLabel("Test message").fill(QUESTION);
      await page.getByRole("button", { name: "Run test" }).click();
      await page.getByRole("heading", { name: "Model reply" }).waitFor({ timeout: 300_000 });
      playgroundTrace = (await page.locator("code.select-all").first().textContent())?.trim() ?? "";
      const reply = (await page.locator("p.whitespace-pre-wrap").first().textContent()) ?? "";
      await shot(page, output, "08-playground-revision2-eur70");
      record("08-playground-revision2", /\b70\b/.test(reply), `draft answer ${/\b70\b/.test(reply) ? "states 70" : "does not state 70"}; reference ${playgroundTrace}`);
      await page.close();
    }

    // 5. The live assistant still answers from revision 1.
    await ask(anon, output, "09-assistant-still-eur60", /\b60\b/);

    // 6. The uploader cannot approve their own revision, even as an administrator.
    {
      const detail = await admin.ok<{ manifest_sha256: string }>("GET", `/admin/knowledge-bases/${BASE_KEY}/revisions/2`);
      const attempt = await admin.call("POST", `/admin/knowledge-bases/${BASE_KEY}/revisions/2/approve`, { manifest_sha256: detail.manifest_sha256, note: "Self-approval attempt.", evidence_trace_ids: [] });
      record("10-self-approval-refused", attempt.status === 403 && errorCode(attempt.body) === "knowledge_self_approval_forbidden", `HTTP ${attempt.status} ${errorCode(attempt.body)}`);
    }

    // 7. An independent prompt manager approves and publishes revision 2.
    {
      const page = await (await contextFor("PROMPT_MANAGER")).newPage();
      await page.goto(`${kbPage}?revision=2`);
      await page.getByRole("button", { name: "Approve" }).click();
      const approve = page.getByRole("dialog");
      await approve.getByLabel("Change note").fill("Checked the 2027 meal allowance against the source and the Playground test.");
      if (playgroundTrace) await approve.getByLabel(/Playground reference IDs/).fill(playgroundTrace);
      await shot(page, output, "11-independent-approval");
      await approve.getByRole("button", { name: "Approve revision" }).click();
      await page.getByRole("button", { name: "Publish revision" }).click();
      const publish = page.getByRole("dialog");
      await publish.getByLabel("Change note").fill("Publish the 2027 meal allowance.");
      await shot(page, output, "12-publication-confirmation");
      await publish.getByRole("button", { name: "Confirm publication" }).click();
      await page.getByText("Revision 2 is now published.").waitFor();
      await shot(page, output, "13-revision-history-published");
      record("13-published", true, "approved and published by a second person");
      await page.close();
    }

    // 8. The live answer changes to EUR 70 with a citation; investigate it in Observability.
    const liveTrace = await ask(anon, output, "14-assistant-revision2-eur70-citation", /\b70\b/);
    if (liveTrace) await openTrace(await contextFor("SUPPORT_ANALYST"), output, "15-observability-retrieval-trace", liveTrace);

    // 9. Restore revision 1 and confirm the answer returns to EUR 60.
    {
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto(`${kbPage}?revision=1`);
      await page.getByRole("button", { name: "Restore" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("Change note").fill("Demonstrate restoring the previous policy set.");
      await dialog.getByText("Newer document versions exist").waitFor();
      await shot(page, output, "16-restore-confirmation");
      await dialog.getByRole("button", { name: "Confirm restoration" }).click();
      await page.getByText("Revision 1 has been restored.").waitFor();
      await shot(page, output, "17-revision1-restored");
      record("17-restored", true, "revision 1 is live again without a second approval");
      await page.close();
    }
    await ask(anon, output, "18-assistant-restored-eur60", /\b60\b/);

    // 10. The prompt text never changed during the knowledge workflow.
    {
      const versions = await admin.ok<{ version: number; status: string }[]>("GET", `/admin/prompts/${PROMPT_KEY}/versions`);
      const active = versions.find((entry) => entry.status === "active");
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto(`/admin/prompts/${PROMPT_KEY}`);
      await page.getByRole("button", { name: /^Version 2/ }).first().waitFor();
      await shot(page, output, "19-prompt-unchanged");
      record("19-prompt-unchanged", active?.version === 2, `active prompt version ${active?.version ?? "none"}`);
      await page.close();
    }

    // 11. Audit history and unauthorized access.
    {
      const page = await (await contextFor("AUDITOR")).newPage();
      await page.goto("/admin/audit");
      await page.getByRole("heading", { name: "Change History" }).first().waitFor();
      await page.waitForLoadState("networkidle");
      await shot(page, output, "20-audit-history");
      record("20-audit-history", true, "auditor reads the knowledge and prompt events");
      await page.close();
    }
    {
      const page = await (await contextFor("SUPPORT_ANALYST")).newPage();
      await page.goto(kbPage);
      await page.getByRole("heading", { name: "Business policies" }).waitFor();
      const upload = await page.getByRole("button", { name: "Upload document" }).count();
      await shot(page, output, "21-support-analyst-read-only");
      record("21-support-analyst-read-only", upload === 0, upload === 0 ? "no upload or revision controls" : "upload control visible");
      await page.close();
    }
    {
      const page = await (await contextFor("NO_ROLE")).newPage();
      await page.goto("/admin");
      await page.getByText("No access assigned").first().waitFor();
      await shot(page, output, "22-no-role-account");
      record("22-no-role-account", true, "signed in with no sections");
      await page.close();
    }
    const refusals: [string, Role, "GET" | "POST", string, unknown][] = [
      ["support analyst uploads", "SUPPORT_ANALYST", "POST", `/admin/knowledge-bases/${BASE_KEY}/documents`, {
        document_key: "unauthorized", title: "Unauthorized", media_type: "text/plain", classification: "synthetic",
        effective_from: "2026-01-01", review_due: null, precedence: 100, content: "Test.", change_note: "Unauthorized.",
      }],
      ["auditor creates a revision", "AUDITOR", "POST", `/admin/knowledge-bases/${BASE_KEY}/revisions`, { source_version: null, change_note: "Unauthorized." }],
      ["no-role account lists knowledge", "NO_ROLE", "GET", "/admin/knowledge-bases", undefined],
      ["support analyst publishes", "SUPPORT_ANALYST", "POST", `/admin/knowledge-bases/${BASE_KEY}/revisions/2/restore`, { expected_published_id: null, change_note: "Unauthorized." }],
    ];
    for (const [label, role, method, route, data] of refusals) {
      const response = await session(role).call(method, route, data);
      record(`23-refused: ${label}`, response.status === 403, `HTTP ${response.status} ${errorCode(response.body)}`);
    }

    // 12. Prompt Management changes behaviour with no document change.
    {
      const versions = await admin.ok<{ id: string; version: number; status: string }[]>("GET", `/admin/prompts/${PROMPT_KEY}/versions`);
      const previous = versions.find((entry) => entry.status === "active");
      const created = await admin.ok<{ version: number }>("POST", `/admin/prompts/${PROMPT_KEY}/versions`, {
        system_prompt: `${GROUNDED}\n- Start every answer with "Policy summary:" and give amounts with the euro sign, for example EUR 60.`,
        change_note: "Ask for a fixed answer format.", source_version: previous?.version ?? null, knowledge: { base_key: BASE_KEY, strategy: "retrieval" },
      });
      const self = await admin.call("POST", `/admin/prompts/${PROMPT_KEY}/versions/${created.version}/publish`, { change_note: "Self-publication attempt.", expected_active_id: previous?.id ?? null });
      record("24-prompt-self-publish-refused", self.status === 403 && errorCode(self.body) === "prompt_self_publish_forbidden", `HTTP ${self.status} ${errorCode(self.body)}`);
      await reviewer.ok("POST", `/admin/prompts/${PROMPT_KEY}/versions/${created.version}/publish`, { change_note: "Publish the answer format.", expected_active_id: previous?.id ?? null });
      const page = await (await contextFor("PROMPT_MANAGER")).newPage();
      await page.goto(`/admin/prompts/${PROMPT_KEY}`);
      await page.getByRole("button", { name: new RegExp(`^Version ${created.version}`) }).first().waitFor();
      await shot(page, output, "25-prompt-new-version-active");
      await page.close();
      await ask(anon, output, "26-assistant-prompt-behaviour-change", /Policy summary/i);
      const now = await reviewer.ok<{ id: string; version: number; status: string }[]>("GET", `/admin/prompts/${PROMPT_KEY}/versions`);
      const active = now.find((entry) => entry.status === "active");
      if (previous) await reviewer.ok("POST", `/admin/prompts/${PROMPT_KEY}/versions/${previous.version}/publish`, { change_note: "Roll back the answer format.", expected_active_id: active?.id ?? null });
      record("27-prompt-rolled-back", Boolean(previous), `prompt v${previous?.version ?? "?"} re-activated in one step`);
    }

    // 13. Optional: the same grounded path on an authorized Bedrock target, then restore Ollama.
    const bedrockModel = process.env.BEDROCK_MODEL;
    if (bedrockModel) {
      const page = await (await contextFor("ADMIN")).newPage();
      await page.goto("/admin/configuration");
      await page.getByRole("button", { name: "Edit settings" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("Provider").selectOption("bedrock");
      await dialog.getByLabel("Bedrock model").selectOption(bedrockModel);
      await dialog.getByText(/Knowledge excerpts allowed for/).waitFor();
      await dialog.getByLabel("Change note").fill(`Select ${bedrockModel} for the synthetic knowledge demonstration.`);
      await shot(page, output, "28-configuration-bedrock-knowledge-scope");
      await dialog.getByRole("button", { name: "Save configuration" }).click();
      await page.getByText("Amazon Bedrock").first().waitFor();
      await page.close();
      const bedrockTrace = await ask(anon, output, "29-assistant-bedrock-citation", /\b60\b/);
      if (bedrockTrace) await openTrace(await contextFor("SUPPORT_ANALYST"), output, "30-observability-bedrock-trace", bedrockTrace);
      const restore = await (await contextFor("ADMIN")).newPage();
      await restore.goto("/admin/configuration");
      await restore.getByRole("button", { name: "Version 1" }).click();
      await restore.getByRole("button", { name: "Restore settings" }).click();
      const confirm = restore.getByRole("dialog");
      await confirm.getByLabel("Change note").fill("Restore the local Ollama configuration.");
      await confirm.getByRole("button", { name: "Confirm restore" }).click();
      await restore.getByText("Ollama").first().waitFor();
      await shot(restore, output, "31-configuration-restored-ollama");
      record("31-configuration-restored", true, "Ollama configuration restored as a new revision");
      await restore.close();
      await ask(anon, output, "32-assistant-ollama-after-restore", /\b60\b/);
    }
  } catch (failure) {
    record("aborted", false, failure instanceof Error ? failure.message.split("\n")[0] ?? "failed" : "failed");
  } finally {
    for (const context of contexts.values()) await context.close();
    await browser.close();
    for (const value of sessions.values()) await value.api.dispose();
  }
  await writeFile(path.join(output, "demo-results.json"), `${JSON.stringify({ base, capturedAt: new Date().toISOString(), results }, null, 2)}\n`, { flag: "wx" });
  const failed = results.filter((entry) => !entry.ok).length;
  console.log(`${results.length} checks; ${failed} failed.`);
  if (failed) process.exitCode = 1;
}

await main();
