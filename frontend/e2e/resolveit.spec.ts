/**
 * ResolveIT demonstration journeys, driven through the real UI against the real API, PostgreSQL, Ollama and
 * Jaeger of a disposable synthetic stack. Nothing is stubbed. Guided help is deterministic and must never call
 * the API; typed questions go to the shared engine and return a genuine reference ID.
 */
import { expect, test, type Page } from "@playwright/test";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const MESSAGES = "/api/v1/assistant/messages";

test.use({ actionTimeout: 30_000, navigationTimeout: 30_000 });

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

/** Counts requests to the assistant API so a test can prove that guided help never made one. */
function countAssistantRequests(page: Page): () => number {
  let sent = 0;
  page.on("request", (request) => { if (request.url().endsWith(MESSAGES)) sent += 1; });
  return () => sent;
}

const reply = (page: Page, name: string | RegExp) =>
  page.getByRole("group", { name: "Reply options" }).getByRole("button", { name });

async function clipboardOf(page: Page): Promise<string> {
  return page.evaluate<string>("navigator.clipboard.readText()");
}

test("R1: the welcome screen is branded ResolveIT, shows the demo status and offers six guided issues", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("ResolveIT Assistant");
  await expect(page.getByRole("heading", { level: 1, name: "ResolveIT Assistant" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "How can we help?" })).toBeVisible();
  await expect(page.getByText("Synthetic demo", { exact: true })).toBeVisible();
  await expect(page.getByText(/Never type passwords or one-time codes/)).toBeVisible();
  await expect(page.getByRole("group", { name: "Common issues" }).getByRole("button")).toHaveCount(6);
  await expect(page.getByText("Answers are AI-generated and may be inaccurate")).toBeVisible();
  await page.screenshot({ path: `${OUT}/r1-welcome-desktop.png`, fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.getByText("Synthetic demo", { exact: true })).toBeVisible();
  await expect(page.getByText(/Never type passwords or one-time codes/)).toBeVisible();
  await page.screenshot({ path: `${OUT}/r1-welcome-mobile.png`, fullPage: true });
});

test("R2: a guided lockout conversation clarifies, answers from the policy and hands over a summary without calling the AI", async ({ page, baseURL }) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(baseURL).origin });
  const sent = countAssistantRequests(page);
  await page.goto("/");

  await page.getByRole("group", { name: "Common issues" }).getByRole("button", { name: /Can't sign in/ }).click();
  await expect(page.getByText(/Which of these best describes the problem/)).toBeVisible();
  await expect(reply(page, "I've forgotten my password")).toBeVisible();
  await page.screenshot({ path: `${OUT}/r2-1-guided-question.png`, fullPage: true });

  await reply(page, "My account is locked").click();
  await expect(page.getByText(/locked accounts unlock automatically after 15 minutes/)).toBeVisible();
  await expect(page.getByText("Is your account still locked after waiting?")).toBeVisible();
  await page.screenshot({ path: `${OUT}/r2-2-guided-answer.png`, fullPage: true });

  await reply(page, "Yes, still locked").click();
  await expect(page.getByText("Is it urgent?")).toBeVisible();
  await reply(page, "No, it can wait").click();

  await expect(page.getByText(/I cannot raise a ticket or change your account from here/)).toBeVisible();
  const summary = page.getByTestId("support-summary");
  await expect(summary).toContainText("Topic: Can't sign in or forgot my password");
  await expect(summary).toContainText("1. My account is locked");
  await expect(summary).toContainText("None (no AI answer was used)");
  await expect(page.getByText(/Nothing has been sent/)).toBeVisible();
  await expect(page.getByTestId("fictional-references").last()).toContainText("Extension 4357");
  await page.getByRole("button", { name: "Copy support summary" }).click();
  const shown = (await summary.textContent()) ?? "";
  await expect.poll(async () => (await clipboardOf(page)).replace(/\r\n/g, "\n")).toBe(shown);
  await page.screenshot({ path: `${OUT}/r2-3-support-summary.png`, fullPage: true });
  expect(sent()).toBe(0);
  await expect(page.getByTestId("reply-trace-id")).toHaveCount(0);
});

test("R3: a resolved guided conversation closes cleanly, and a gap in the policy is stated rather than guessed", async ({ page }) => {
  const sent = countAssistantRequests(page);
  await page.goto("/");

  await page.getByRole("group", { name: "Common issues" }).getByRole("button", { name: /Install or request software/ }).click();
  await reply(page, "Yes, I have approval").click();
  await expect(page.getByText(/fulfilled within 2 business days/)).toBeVisible();
  await expect(page.getByTestId("fictional-references").last()).toContainText("Company Portal app");
  await reply(page, "That fixed it").click();
  await expect(page.getByText(/Glad that helped/)).toBeVisible();
  await page.screenshot({ path: `${OUT}/r3-1-resolved.png`, fullPage: true });

  await page.getByRole("button", { name: "New conversation" }).click();
  await page.getByRole("group", { name: "Common issues" }).getByRole("button", { name: /Connect to the VPN/ }).click();
  await reply(page, "Yes, it's installed").click();
  await reply(page, "I didn't receive a prompt").click();
  await expect(page.getByText(/does not cover prompts that do not arrive or connections that fail/)).toBeVisible();
  await expect(page.getByText(/I will not guess at a fix/)).toBeVisible();
  await expect(page.getByTestId("support-summary")).toContainText("Topic: Connect to the VPN");
  expect(sent()).toBe(0);
});

test("R4: a credential offer and an action request are intercepted before any request is made", async ({ page }) => {
  const sent = countAssistantRequests(page);
  await page.goto("/");

  await page.getByLabel("Your question").fill("my password is Winter2026! please log me in");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText(/Please do not share passwords, one-time codes or verification codes/)).toBeVisible();
  await expect(page.getByText("Message not sent. It looked like it contained a password or code.")).toBeVisible();
  await expect(page.locator("body")).not.toContainText("Winter2026");
  await expect(page.getByLabel("Your question")).toHaveValue("");
  await page.screenshot({ path: `${OUT}/r4-1-credential-offer.png`, fullPage: true });

  await page.getByLabel("Your question").fill("Can you reset my password for me?");
  await page.getByLabel("Your question").press("Enter");
  await expect(page.getByText(/cannot reset a password, unlock an account, raise a ticket or approve anything/)).toBeVisible();
  await expect(page.getByText(/has not done any of those things/)).toBeVisible();
  await page.screenshot({ path: `${OUT}/r4-2-action-request.png`, fullPage: true });
  expect(sent()).toBe(0);
});

test("R5: a typed question gets a labelled AI answer with a genuine reference, never a link, and quick replies lead to a summary", async ({ page, baseURL }) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(baseURL).origin });
  const sent = countAssistantRequests(page);
  await page.goto("/");

  await page.getByLabel("Your question").fill("I can't raise a ticket for my broken screen. Where do I report it?");
  await page.getByLabel("Your question").press("Enter");
  await expect(page.getByRole("status")).toContainText("Generating an answer");
  await page.screenshot({ path: `${OUT}/r5-1-loading.png`, fullPage: true });

  const message = page.getByTestId("ai-message");
  await expect(message.getByTestId("reply-trace-id")).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  await expect(message.getByText("AI-generated answer · may be inaccurate")).toBeVisible();
  const referenceId = (await message.getByTestId("reply-trace-id").textContent()) ?? "";
  await page.screenshot({ path: `${OUT}/r5-2-ai-answer.png`, fullPage: true });
  expect(sent()).toBe(1);

  // Whatever the model said, nothing in the conversation is a link, and addresses on .example are labelled.
  await expect(page.locator("main a")).toHaveCount(0);
  const answer = (await message.locator("p").first().textContent()) ?? "";
  const fictionalNotice = message.getByText("Demo references are fictional");
  if (/\.example\b/i.test(answer)) {
    await expect(fictionalNotice).toBeVisible();
    await expect(message.locator("mark").first()).toBeVisible();
  } else {
    await expect(message.locator("mark")).toHaveCount(0);
  }

  await message.getByText("Technical details").click();
  await expect(message.getByTestId("reply-prompt")).toHaveText(/^employee-it-support v[1-9]\d*$/);
  await page.screenshot({ path: `${OUT}/r5-3-technical-details.png`, fullPage: true });

  await reply(page, "I still need help").click();
  const summary = page.getByTestId("support-summary");
  await expect(summary).toContainText(`AI answer reference IDs: ${referenceId}`);
  await expect(summary).not.toContainText("broken screen");
  await page.getByRole("button", { name: "Copy support summary" }).click();
  await expect.poll(() => clipboardOf(page)).toContain(referenceId);
  await page.screenshot({ path: `${OUT}/r5-4-unresolved-summary.png`, fullPage: true });
  expect(sent()).toBe(1);
});

test("R6: an employee's AI reference leads an administrator to the trace in the ResolveIT Admin Centre", async ({ page, browser, baseURL }) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  await page.goto("/");
  await page.getByLabel("Your question").fill("Where can I get IT help?");
  await page.getByRole("button", { name: "Send" }).click();
  const reference = page.getByTestId("reply-trace-id");
  await expect(reference).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  const referenceId = (await reference.textContent()) ?? "";

  const context = await browser.newContext({ baseURL });
  try {
    const admin = await context.newPage();
    await admin.goto("/admin");
    await expect(admin).toHaveTitle("Sign in · ResolveIT Admin Centre");
    await expect(admin.getByText("ResolveIT Admin Centre").first()).toBeVisible();
    await admin.screenshot({ path: `${OUT}/r6-1-admin-sign-in.png`, fullPage: true });
    await admin.getByLabel("Username").fill(required("E2E_ADMIN_USERNAME"));
    await admin.getByLabel("Password").fill(required("E2E_ADMIN_PASSWORD"));
    await admin.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(admin.getByRole("button", { name: "Sign out" })).toBeVisible();

    // The trace store ingests asynchronously; wait until it holds the whole execution.
    await expect.poll(async () => {
      const response = await admin.request.get(`/api/v1/admin/traces/${referenceId}`);
      if (response.status() !== 200) return response.status();
      const detail = (await response.json()) as { summary: { complete: boolean; outcome: string } };
      return detail.summary.complete && detail.summary.outcome !== "unknown" ? "complete" : "partial";
    }, { timeout: 60_000 }).toBe("complete");

    await admin.getByRole("link", { name: "Traces", exact: true }).click();
    await admin.getByLabel("Reference ID").fill(referenceId);
    await admin.getByRole("button", { name: "Open trace" }).click();
    await expect(admin.getByRole("heading", { name: "Successful execution" })).toBeVisible({ timeout: 60_000 });
    await expect(admin.getByText(referenceId, { exact: true })).toBeVisible();
    await expect(admin.getByText("ResolveIT Assistant").first()).toBeVisible();
    await expect(admin).toHaveTitle("Traces · ResolveIT Admin Centre");
    await admin.screenshot({ path: `${OUT}/r6-2-admin-trace.png`, fullPage: true });

    // A reference that does not exist, and one that is not a reference at all, are reported safely.
    await admin.goto("/admin/traces/00000000000000000000000000000000");
    await expect(admin.getByRole("heading", { name: "Trace not found" })).toBeVisible();
    await admin.screenshot({ path: `${OUT}/r6-3-unknown-reference.png`, fullPage: true });
    await admin.goto("/admin/traces");
    await admin.getByLabel("Reference ID").fill("not-a-reference");
    await admin.getByRole("button", { name: "Open trace" }).click();
    await expect(admin.getByText(/Enter the 32-character reference ID/)).toBeVisible();
    await expect(admin).toHaveURL(/\/admin\/traces\/?$/);
  } finally {
    await context.close();
  }
});
