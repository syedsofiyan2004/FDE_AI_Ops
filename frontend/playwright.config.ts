import { defineConfig } from "@playwright/test";

const unavailable = /@jaeger-unavailable/;
const handover = /@handover/;
const traceStoreDown = process.env.E2E_JAEGER_UNAVAILABLE === "1";
const handoverRun = process.env.E2E_HANDOVER === "1";

export default defineConfig({
  testDir: "./e2e",
  ...(traceStoreDown ? { grep: unavailable } : handoverRun ? { grep: handover }
    : { grepInvert: /@jaeger-unavailable|@handover/ }),
  timeout: 240_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8080",
    channel: "msedge",
    headless: true,
    viewport: { width: 1280, height: 900 },
  },
});
