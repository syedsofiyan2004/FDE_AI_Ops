import { randomUUID } from "node:crypto";
import { defineConfig } from "@playwright/test";

const unavailable = /@jaeger-unavailable/;
const handover = /@handover/;
const traceStoreDown = process.env.E2E_JAEGER_UNAVAILABLE === "1";
const handoverRun = process.env.E2E_HANDOVER === "1";
const runId = process.env.REGRESSION_RUN_ID ?? "";
if (!/^[0-9a-f]{24}$/.test(runId)) throw new Error("A verifier-owned regression run is required.");

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/verify-target.ts",
  outputDir: `test-results/${runId}/${randomUUID()}`,
  ...(traceStoreDown ? { grep: unavailable } : handoverRun ? { grep: handover }
    : { grepInvert: /@jaeger-unavailable|@handover/ }),
  timeout: 240_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.REGRESSION_WEB_URL,
    channel: "msedge",
    headless: true,
    viewport: { width: 1280, height: 900 },
  },
});
