import { writeFile } from "node:fs/promises";

import { expect, test, type APIRequestContext } from "@playwright/test";

const JAEGER_URL = process.env.REGRESSION_JAEGER_URL;
const SCREENSHOT_DIR = process.env.E2E_SCREENSHOT_DIR ?? "test-results";

interface JaegerTraceResponse {
  result: { resourceSpans: { scopeSpans: { spans: {
    name: string;
    attributes?: { key: string; value: { intValue?: string } }[];
  }[] }[] }[] };
}

async function fetchTrace(
  request: APIRequestContext,
  traceId: string,
): Promise<JaegerTraceResponse | null> {
  const response = await request.get(`${JAEGER_URL}/api/v3/traces/${traceId}`);
  return response.ok() ? ((await response.json()) as JaegerTraceResponse) : null;
}

async function exportedSpanNames(request: APIRequestContext, traceId: string): Promise<string[]> {
  const trace = await fetchTrace(request, traceId);
  return (trace?.result.resourceSpans ?? []).flatMap((resource) =>
    resource.scopeSpans.flatMap((scope) => scope.spans.map((span) => span.name)),
  );
}

test("AC-S1: the reference application returns an answer with prompt, model, latency and reference ID", async ({
  page,
}) => {
  await page.goto("/reference");
  await expect(page.getByText(/AI-generated answers can be wrong/)).toBeVisible();

  await page.getByLabel("Your question").fill("How much can I spend on meals on a full travel day?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByRole("status")).toBeVisible();

  const traceId = page.getByTestId("reply-trace-id");
  await expect(traceId).toHaveText(/^[0-9a-f]{32}$/, { timeout: 180_000 });
  await expect(traceId).toBeHidden();
  await page.getByText("Technical details", { exact: true }).click();
  await expect(traceId).toBeVisible();
  const prompt = page.getByTestId("reply-prompt");
  await expect(prompt).toHaveText(/^business-policy-assistant v[1-9]\d*$/);
  const displayedVersion = (await prompt.textContent())?.match(/v(\d+)$/)?.[1];
  await expect(page.getByTestId("reply-model")).toHaveText("qwen2.5:1.5b");
  await expect(page.getByTestId("reply-latency")).toHaveText(/^\d+\.\d s$/);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/ac-s1-assistant-ui.png`, fullPage: true });

  const id = (await traceId.textContent()) ?? "";
  await expect
    .poll(() => exportedSpanNames(page.request, id), { timeout: 30_000 })
    .toEqual(
      expect.arrayContaining([
        "POST /api/v1/assistant/messages",
        "ai_engine.execute",
        "prompt.resolve_active",
        "chat qwen2.5:1.5b",
      ]),
    );
  const trace = await fetchTrace(page.request, id);
  const allSpans = trace?.result.resourceSpans.flatMap((resource) =>
    resource.scopeSpans.flatMap((scope) => scope.spans)) ?? [];
  const chat = allSpans.find((span) => span.name === "chat qwen2.5:1.5b");
  expect(displayedVersion).toBeDefined();
  expect(String(chat?.attributes?.find(({ key }) => key === "aiops.prompt.version")?.value.intValue))
    .toBe(displayedVersion);
  await writeFile(
    `${SCREENSHOT_DIR}/ac-s12-jaeger-trace.json`,
    `${JSON.stringify(trace, null, 2)}\n`,
  );

  await page.goto(`${JAEGER_URL}/trace/${id}`);
  await expect(page.getByText("ai_engine.execute").first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("chat qwen2.5:1.5b").first()).toBeVisible();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/ac-s12-jaeger-trace.png`, fullPage: true });
});

test("AC-S8 (UI): a blank question cannot be sent", async ({ page }) => {
  await page.goto("/reference");
  await page.getByLabel("Your question").fill("     ");
  await expect(page.getByRole("button", { name: "Send" })).toBeDisabled();
});
