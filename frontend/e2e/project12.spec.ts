/**
 * Project 12 journeys: AI Operations Hub as the primary entry point and the Policy Assistant reference application,
 * driven through the real UI against the real API, PostgreSQL, Ollama and Jaeger of a disposable synthetic stack.
 * Nothing is stubbed.
 */
import { expect, test } from "@playwright/test";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const MESSAGES = "/api/v1/assistant/messages";

test.use({ actionTimeout: 30_000, navigationTimeout: 30_000 });

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} for the local browser acceptance run.`);
  return value;
}

test("P1: the root opens the AI Operations Hub sign-in, branded with one Preview indicator and no IT help desk", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page).toHaveTitle("Sign in · AI Operations Hub");
  await expect(page.getByText("Self-Serve Customer Admin Portal").first()).toBeVisible();
  await expect(page.getByRole("link", { name: /Reference Application/ })).toHaveAttribute("href", "/reference");
  await expect(page.locator("body")).not.toContainText(/ResolveIT|service desk|Synthetic demo/i);

  await page.getByLabel("Username").fill(required("E2E_ADMIN_USERNAME"));
  await page.getByLabel("Password").fill(required("E2E_ADMIN_PASSWORD"));
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await expect(page.getByText("Preview", { exact: true })).toHaveCount(1);
  await expect(page.getByRole("list", { name: "Readiness checks" })).toBeVisible();
  await expect(page.getByText("business-policy-assistant").first()).toBeVisible();
  await page.screenshot({ path: `${OUT}/p1-overview.png`, fullPage: true });
});

test("P2: the reference application answers from the policy with a genuine reference that opens in Observability", async ({ page, browser, baseURL }) => {
  if (!baseURL) throw new Error("Missing browser base URL.");
  let sent = 0;
  page.on("request", (request) => { if (request.url().endsWith(MESSAGES)) sent += 1; });
  await page.goto("/reference");
  await expect(page.getByRole("heading", { level: 1, name: "Policy Assistant" })).toBeVisible();
  await page.getByRole("group", { name: "Suggested questions" }).getByRole("button", { name: "What is the hotel limit per night?" }).click();
  expect(sent).toBe(0);
  await page.getByRole("button", { name: "Send" }).click();

  const message = page.getByTestId("ai-message");
  const reference = message.getByTestId("reply-trace-id");
  await expect(reference).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  await expect(reference).toBeHidden();
  await message.getByText("Technical details").click();
  await expect(reference).toBeVisible();
  await expect(message.getByTestId("reply-prompt")).toHaveText(/^business-policy-assistant v[1-9]\d*$/);
  const referenceId = (await reference.textContent()) ?? "";
  await page.screenshot({ path: `${OUT}/p2-reference-answer.png`, fullPage: true });
  expect(sent).toBe(1);

  const context = await browser.newContext({ baseURL });
  try {
    const admin = await context.newPage();
    await admin.goto("/admin");
    await admin.getByLabel("Username").fill(required("E2E_ADMIN_USERNAME"));
    await admin.getByLabel("Password").fill(required("E2E_ADMIN_PASSWORD"));
    await admin.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(admin.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
    await expect.poll(async () => {
      const response = await admin.request.get(`/api/v1/admin/traces/${referenceId}`);
      if (response.status() !== 200) return response.status();
      const detail = (await response.json()) as { summary: { complete: boolean; outcome: string } };
      return detail.summary.complete && detail.summary.outcome !== "unknown" ? "complete" : "partial";
    }, { timeout: 60_000 }).toBe("complete");

    await admin.getByLabel("Investigate a reference ID").fill(referenceId);
    await admin.getByRole("button", { name: "Open trace" }).click();
    await expect(admin.getByRole("heading", { name: "Successful execution" })).toBeVisible({ timeout: 60_000 });
    await expect(admin.getByText("Reference application").first()).toBeVisible();
    await expect(admin).toHaveTitle("Observability · AI Operations Hub");
    await admin.screenshot({ path: `${OUT}/p2-observability-trace.png`, fullPage: true });

    await admin.goto("/admin/traces/00000000000000000000000000000000");
    await expect(admin.getByRole("heading", { name: "Trace not found" })).toBeVisible();
    await admin.goto("/admin");
    await admin.getByLabel("Investigate a reference ID").fill("not-a-reference");
    await admin.getByRole("button", { name: "Open trace" }).click();
    await expect(admin.getByText(/A reference ID has 32 characters/)).toBeVisible();
    await expect(admin).toHaveURL(/\/admin$/);
  } finally {
    await context.close();
  }
});

test("P3: a message that looks like a password is withheld before any request", async ({ page }) => {
  let sent = 0;
  page.on("request", (request) => { if (request.url().endsWith(MESSAGES)) sent += 1; });
  await page.goto("/reference");
  await page.getByLabel("Your question").fill("my password is Winter2026! please check my claim");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText(/Message not sent/)).toBeVisible();
  await expect(page.getByText("Winter2026!")).toHaveCount(0);
  expect(sent).toBe(0);
});
