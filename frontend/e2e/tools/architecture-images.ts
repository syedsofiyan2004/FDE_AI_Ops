/**
 * Renders the architecture page's diagrams to PNG with the installed Microsoft Edge channel.
 *
 *   node e2e/tools/architecture-images.ts
 *
 * Reads `docs/architecture/ai-operations-hub-architecture.html` and writes one image per flow,
 * the overview and the full page to `docs/architecture/images/`. The page is static: no network.
 */
import path from "node:path";
import { pathToFileURL } from "node:url";

import { chromium } from "@playwright/test";

const root = path.resolve(import.meta.dirname, "../../../docs/architecture");
const page = pathToFileURL(path.join(root, "ai-operations-hub-architecture.html")).href;
const flows: Record<string, string> = {
  all: "diagram-all", employee: "diagram-employee", playground: "diagram-playground", change: "diagram-change",
  investigate: "diagram-investigate", bedrock: "diagram-bedrock", knowledge: "diagram-knowledge",
  grounded: "diagram-grounded", "grounded-bedrock": "diagram-grounded-bedrock",
};

const browser = await chromium.launch({ channel: "msedge", headless: true });
const context = await browser.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
const tab = await context.newPage();
await tab.route("**/*", (route) => (route.request().url().startsWith("file:") ? route.continue() : route.abort()));
for (const [flow, name] of Object.entries(flows)) {
  await tab.goto(`${page}?view=diagram&flow=${flow}`);
  await tab.locator("#diagram svg").waitFor();
  await tab.locator("#diagram").screenshot({ path: path.join(root, "images", `${name}.png`) });
}
await tab.goto(`${page}?flow=grounded`);
await tab.locator("#diagram svg").waitFor();
await tab.screenshot({ path: path.join(root, "images", "full-page.png"), fullPage: true });
await browser.close();
console.log(`Rendered ${Object.keys(flows).length + 1} images.`);
