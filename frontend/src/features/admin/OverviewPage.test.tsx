import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { adminApi, type AuditEvent, type CurrentUser, type Permission } from "@/features/admin/api";
import { OverviewPage } from "@/features/admin/OverviewPage";

const KEY = "business-policy-assistant";
const TRACE_ID = "0123456789abcdef0123456789abcdef";

function person(permissions: Permission[]): CurrentUser {
  return {
    id: "u", username: "synthetic.user", display_name: "Synthetic", disabled: false, bundles: [], permissions,
    expires_at: "2026-12-10T00:00:00Z",
  };
}

function event(action: string, note: string | null): AuditEvent {
  return {
    id: `${action}-${note ?? "none"}`, occurred_at: "2026-12-10T06:00:00Z", actor_id: "a", actor_username: "synthetic.admin",
    action, target_type: "runtime_config_version", target_id: null, before: null, after: null, change_note: note,
    trace_id: null, prompt: null,
  };
}

const everything: Permission[] = [
  "prompts:read", "prompts:write", "prompts:publish", "playground:run", "config:read", "config:write", "traces:read",
  "audit:read", "users:manage",
];

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn<typeof fetch>(() => Promise.resolve(new Response(
    JSON.stringify({ status: "not_ready", checks: { database: "ok", ollama: "failed", model: "skipped", active_prompt: "ok" }, trace_id: TRACE_ID }),
    { status: 503, headers: { "Content-Type": "application/json" } }))));
  vi.spyOn(adminApi, "workspace").mockResolvedValue({ reference_prompt_key: KEY, deployment_mode: "research" });
  vi.spyOn(adminApi, "prompts").mockResolvedValue([{
    id: "p", key: KEY, name: "Business policy assistant", description: "", active_version: 1, latest_version: 2,
    updated_at: "2026-12-10T06:00:00Z",
  }]);
  vi.spyOn(adminApi, "runtimeCurrent").mockResolvedValue({
    id: "c", version: 3, is_active: true, change_note: "", created_by: null, created_at: "2026-12-10T06:00:00Z",
    restored_from_version: 1,
    settings: { model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 512, timeout_seconds: 120, keep_alive: "10m" },
  });
  vi.spyOn(adminApi, "auditEvents").mockResolvedValue([
    event("auth.sign_in", null), event("config.restored", "Restore working settings"), event("prompt.published", "TE 1.1"),
  ]);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("shows only genuine, permitted state: readiness checks, the reference prompt and the active configuration", async () => {
  render(<OverviewPage user={person(everything)} />);

  const checks = within(await screen.findByRole("list", { name: "Readiness checks" }));
  expect(screen.getByText("Not ready")).toBeVisible();
  expect(checks.getByText("Local model service").parentElement).toHaveTextContent("Failed");
  expect(checks.getByText("Configured model").parentElement).toHaveTextContent("Not checked");
  expect(await screen.findByText("Business policy assistant")).toBeVisible();
  expect(screen.getByText("A newer saved version (v2) is not active.")).toBeVisible();
  expect(screen.getByRole("link", { name: /Open in Prompt Management/ })).toHaveAttribute("href", `/admin/prompts/${KEY}`);
  expect(await screen.findByText("Version 3")).toBeVisible();
  expect(screen.getByText("120 s")).toBeVisible();
  expect(document.body.textContent).not.toMatch(/error rate|availability|requests per|uptime/i);
});

it("lists recent prompt, runtime and access changes and leaves out sign-in events", async () => {
  render(<OverviewPage user={person(everything)} />);
  const changes = within(await screen.findByRole("list", { name: "Recent administrative changes" }));
  expect(changes.getAllByRole("listitem")).toHaveLength(2);
  expect(changes.getByText("Runtime settings restored")).toBeVisible();
  expect(changes.queryByText(/Signed in/)).not.toBeInTheDocument();
  expect(adminApi.auditEvents).toHaveBeenCalledWith(new URLSearchParams({ limit: "50" }));
});

it("offers only the tasks a role allows, and never reads data the role cannot see", async () => {
  render(<OverviewPage user={person(["traces:read", "prompts:read", "config:read"])} />);
  const tasks = within(await screen.findByRole("list", { name: "Common tasks" }));
  expect(tasks.getAllByRole("link").map((link) => link.querySelector("span span")?.textContent)).toEqual([
    "Investigate failed executions", "Generate a genuine execution",
  ]);
  expect(tasks.getByRole("link", { name: /Investigate failed executions/ })).toHaveAttribute("href", "/admin/traces?range=24h&outcome=failed");
  expect(adminApi.auditEvents).not.toHaveBeenCalled();
  expect(screen.queryByText("Recent administrative changes")).not.toBeInTheDocument();
});

it("validates a reference ID before opening its trace", async () => {
  const assign = vi.fn();
  vi.stubGlobal("location", { ...window.location, assign });
  render(<OverviewPage user={person(["traces:read"])} />);
  const user = userEvent.setup();
  const box = screen.getByLabelText("Investigate a reference ID");

  await user.type(box, "not-a-reference");
  await user.click(screen.getByRole("button", { name: "Open trace" }));
  expect(screen.getByText(/A reference ID has 32 characters/)).toBeVisible();
  expect(assign).not.toHaveBeenCalled();

  await user.clear(box);
  await user.type(box, ` ${TRACE_ID.toUpperCase()} `);
  await user.click(screen.getByRole("button", { name: "Open trace" }));
  expect(assign).toHaveBeenCalledWith(`/admin/traces/${TRACE_ID}`);
});

it("states the preview limitations once, including the research deployment mode", async () => {
  render(<OverviewPage user={person([])} />);
  expect(await screen.findByText(/Research deployment mode: no prompt and model combination is approved for unrestricted use/)).toBeVisible();
  expect(screen.getAllByText(/approved for unrestricted use/)).toHaveLength(1);
});
