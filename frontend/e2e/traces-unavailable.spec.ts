import { expect, test } from "@playwright/test";

const OUT = process.env.E2E_SCREENSHOT_DIR ?? "test-results";
const UNAVAILABLE = "Trace data is unavailable because the trace store cannot be reached. No trace data is shown.";

// Runs only with E2E_JAEGER_UNAVAILABLE=1, against an API whose trace store address is unreachable.
test("AC-TRC @jaeger-unavailable: the explorer says trace data is unavailable instead of showing none", async ({ page }) => {
  const username = process.env.E2E_ADMIN_USERNAME;
  const password = process.env.E2E_ADMIN_PASSWORD;
  if (!username || !password) throw new Error("Set E2E_ADMIN_USERNAME and E2E_ADMIN_PASSWORD.");

  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("link", { name: /^Observability/ }).click();

  await expect(page.getByRole("alert")).toContainText(UNAVAILABLE);
  await expect(page.getByRole("alert")).toContainText(/Reference ID [0-9a-f]{32}/);
  await expect(page.getByRole("table")).toHaveCount(0);
  await expect(page.getByText("No executions match these filters.")).toHaveCount(0);
  await page.screenshot({ path: `${OUT}/ac-trc-trace-store-unavailable.png`, fullPage: true });

  await page.goto(`/admin/traces/${"0".repeat(31)}1`);
  await expect(page.getByRole("heading", { name: "Trace unavailable" })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText(UNAVAILABLE);
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();

  const assistant = await page.request.post("/api/v1/assistant/messages", {
    data: { message: "How do I reset my password?" }, timeout: 180_000,
  });
  expect(assistant.status()).toBe(200);
});
