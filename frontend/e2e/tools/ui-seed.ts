/**
 * Seeds a DISPOSABLE local stack with genuine synthetic activity so the admin screens can be reviewed
 * with real data: employee questions, a draft prompt, a playground run, a configuration timeout drill
 * and its restoration. Every record is created through the same public APIs the UI uses; nothing is
 * inserted into the database directly and nothing is fabricated.
 *
 * Run it only against a throwaway stack (never the ordinary development database):
 *   E2E_BASE_URL=... E2E_ADMIN_USERNAME=... E2E_ADMIN_PASSWORD=... \
 *   E2E_ANALYST_USERNAME=... E2E_MANAGER_USERNAME=... E2E_AUDITOR_USERNAME=... \
 *   UI_FIXTURES=<path.json> node e2e/tools/ui-seed.ts
 */
import { writeFile } from "node:fs/promises";

import { request, type APIRequestContext } from "@playwright/test";

import type { PlaygroundResult, RuntimeVersion, Version } from "../../src/features/admin/contracts";

const KEY = "business-policy-assistant";

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name}.`);
  return value;
}

interface Session {
  api: APIRequestContext;
  headers: Record<string, string>;
}

async function signIn(base: string, username: string, password: string): Promise<Session> {
  const origin = new URL(base).origin;
  const api = await request.newContext({ baseURL: base, extraHTTPHeaders: { Origin: origin } });
  const login = await api.post("/api/v1/auth/login", { data: { username, password } });
  if (login.status() !== 200) throw new Error(`Sign-in failed with HTTP ${login.status()}.`);
  const csrf = (await api.storageState()).cookies.find(({ name }) => name === "aiops_csrf")?.value;
  if (!csrf) throw new Error("Missing CSRF cookie after sign-in.");
  return { api, headers: { Origin: origin, "X-CSRF-Token": csrf } };
}

async function json<T>(response: Awaited<ReturnType<APIRequestContext["get"]>>, expected: number): Promise<T> {
  if (response.status() !== expected) {
    throw new Error(`Expected HTTP ${expected} but received ${response.status()} for ${response.url()}.`);
  }
  return (await response.json()) as T;
}

async function ask(api: APIRequestContext, message: string): Promise<{ status: number; traceId: string; version?: number }> {
  const response = await api.post("/api/v1/assistant/messages", { data: { message }, timeout: 240_000 });
  const body = (await response.json()) as { trace_id?: string; error?: { trace_id?: string }; prompt?: { version: number } };
  const traceId = body.trace_id ?? body.error?.trace_id ?? "";
  return { status: response.status(), traceId, ...(body.prompt ? { version: body.prompt.version } : {}) };
}

async function main(): Promise<void> {
  const base = required("E2E_BASE_URL");
  const out = required("UI_FIXTURES");
  const admin = await signIn(base, required("E2E_ADMIN_USERNAME"), required("E2E_ADMIN_PASSWORD"));
  const employee = await request.newContext({ baseURL: base });

  const { users } = await json<{ users: { id: string; username: string; bundles: string[] }[] }>(
    await admin.api.get("/api/v1/admin/users"), 200);
  const grants: [string, string][] = [
    [required("E2E_MANAGER_USERNAME"), "prompt_manager"],
    [required("E2E_ANALYST_USERNAME"), "support_analyst"],
    [required("E2E_AUDITOR_USERNAME"), "auditor"],
  ];
  for (const [username, bundle] of grants) {
    const account = users.find((user) => user.username === username);
    if (!account) throw new Error(`Missing synthetic account ${username}.`);
    await json(await admin.api.put(`/api/v1/admin/users/${account.id}/bundles`, {
      headers: admin.headers, data: { bundles: [bundle] } }), 200);
  }

  const original = await json<RuntimeVersion>(await admin.api.get("/api/v1/admin/runtime-config"), 200);
  const versions = await json<Version[]>(await admin.api.get(`/api/v1/admin/prompts/${KEY}/versions`), 200);
  const active = versions.find(({ status }) => status === "active");
  if (!active) throw new Error("The seeded employee prompt has no active version.");

  const success = await ask(employee, "How do I connect to the VPN from home?");
  if (success.status !== 200) throw new Error(`Employee question returned HTTP ${success.status}.`);

  const draft = await json<Version>(await admin.api.post(`/api/v1/admin/prompts/${KEY}/versions`, {
    headers: admin.headers,
    data: {
      system_prompt: active.system_prompt.replace(
        "at most five sentences", "at most three sentences"),
      change_note: "Synthetic UI review draft: ask for shorter answers.",
      source_version: active.version,
    },
  }), 201);

  const playground = await json<PlaygroundResult>(await admin.api.post("/api/v1/admin/playground", {
    headers: admin.headers, timeout: 240_000,
    data: { prompt_key: KEY, prompt_version: draft.version, message: "How do I request new software?" },
  }), 200);

  let faulty: RuntimeVersion | null = null;
  let failed: { status: number; traceId: string } | undefined;
  let restored: RuntimeVersion | null = null;
  try {
    faulty = await json<RuntimeVersion>(await admin.api.post("/api/v1/admin/runtime-config", {
      headers: admin.headers,
      data: {
        settings: { ...original.settings, timeout_seconds: 1, max_output_tokens: 1024 },
        change_note: "Synthetic recovery drill: set a one-second model timeout.",
        expected_version: original.version,
      },
    }), 201);
    failed = await ask(employee,
      "Give a detailed step-by-step guide for troubleshooting VPN sign-in on a fictional work laptop.");
  } finally {
    const live = await json<RuntimeVersion>(await admin.api.get("/api/v1/admin/runtime-config"), 200);
    if (faulty && live.id === faulty.id) {
      restored = await json<RuntimeVersion>(await admin.api.post(
        `/api/v1/admin/runtime-config/versions/${original.version}/restore`, {
          headers: admin.headers,
          data: { change_note: "Synthetic recovery drill: restore the last working settings.",
            expected_version: live.version },
        }), 201);
    }
  }
  if (!faulty || !failed || !restored) throw new Error("The recovery drill did not complete.");
  if (failed.status !== 504) {
    throw new Error(`The one-second timeout drill returned HTTP ${failed.status}, not 504; nothing was fabricated.`);
  }
  const recovered = await ask(employee, "In one sentence, where can I ask for IT help?");

  await writeFile(out, `${JSON.stringify({
    baseUrl: base,
    originalConfiguration: original.version,
    faultyConfiguration: faulty.version,
    restoredConfiguration: restored.version,
    activePrompt: active.version,
    draftPrompt: draft.version,
    traces: {
      success: success.traceId,
      playground: playground.trace_id,
      failed: failed.traceId,
      recovered: recovered.traceId,
    },
  }, null, 2)}\n`, { flag: "wx" });
  await admin.api.dispose();
  await employee.dispose();
  console.log(`Seeded. Fixtures written to ${out}.`);
}

await main();
