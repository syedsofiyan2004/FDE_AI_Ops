import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { adminApi, type CurrentUser, type TraceDetail, type TraceSearchResult } from "@/features/admin/api";
import type { TraceSpan, TraceSummary } from "@/features/admin/contracts";
import { TraceDetailPage } from "@/features/admin/TraceDetailPage";
import { TracesPage } from "@/features/admin/TracesPage";

const traceId = "4bf92f3577b34da6a3ce929d0e0e4736";
const analyst: CurrentUser = {
  id: "analyst", username: "synthetic.analyst", display_name: "Synthetic Analyst", disabled: false,
  bundles: ["support_analyst"], permissions: ["prompts:read", "config:read", "traces:read"],
  expires_at: "2026-12-08T18:00:00Z",
};
const summary: TraceSummary = {
  trace_id: traceId, started_at: "2026-12-08T06:00:00Z", duration_ms: 1698, source: "employee_assistant",
  outcome: "failed", error_code: "ai_backend_timeout", http_status: 504,
  prompt: { key: "employee-it-support", version: 1, version_id: "f1c737df-d669-46e5-bdc2-be62885e2416" },
  configuration_version: 2, model: "qwen2.5:1.5b", span_count: 3, complete: true,
};
const span = (overrides: Partial<TraceSpan>): TraceSpan => ({
  span_id: "0000000000000001", parent_span_id: null, depth: 0, name: "POST /api/v1/assistant/messages",
  category: "http_request", kind: "server", start_offset_ms: 0, duration_ms: 1700, self_time_ms: 2,
  status: "error", error_code: null, orphan: false, attributes: [], ...overrides,
});
const detail: TraceDetail = {
  summary, service: { name: "aiops-hub-api", version: "0.1.0", environment: "local" },
  execution: {
    prompt: summary.prompt,
    configuration: { version: 2, version_id: "dbbe2221-9af0-4314-939b-30b78f691a5f", model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 1024, timeout_seconds: 1, keep_alive: "10m" },
    response: { model: null, finish_reason: null, input_tokens: null, output_tokens: null },
    timings: { total_ms: 1698, model_call_ms: 1680, model_load_ms: null, prompt_evaluation_ms: null, generation_ms: null, engine_overhead_ms: 18 },
    history_messages: 0,
  },
  spans: [
    span({}),
    span({ span_id: "0000000000000002", parent_span_id: "0000000000000001", depth: 1, name: "ai_engine.execute", category: "execution", kind: "internal", start_offset_ms: 1, duration_ms: 1698, error_code: "ai_backend_timeout" }),
    span({ span_id: "0000000000000003", parent_span_id: "0000000000000002", depth: 2, name: "chat qwen2.5:1.5b", category: "model_call", kind: "client", start_offset_ms: 10, duration_ms: 1680, self_time_ms: 1680, error_code: "ai_backend_timeout" }),
  ],
  findings: [{ kind: "failure", span_id: "0000000000000003", error_code: "ai_backend_timeout", duration_ms: null, share: null, count: null, recent: null }],
  truncated: false,
};
const results: TraceSearchResult = {
  window_start: "2026-12-08T05:00:00Z", window_end: "2026-12-08T06:00:00Z", examined: 1, limited: false, items: [summary],
};

beforeEach(() => {
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/admin/traces");
  vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("keeps rarely used filters in a panel but still shows every applied value", async () => {
  window.history.replaceState(null, "", "/admin/traces?outcome=failed&range=24h&min_ms=1500&prompt=employee-it-support");
  vi.spyOn(adminApi, "searchTraces").mockResolvedValue(results);
  render(<TracesPage user={analyst} />);

  expect(await screen.findByRole("table")).toBeVisible();
  const applied = within(screen.getByRole("list", { name: "Applied filters" }));
  for (const text of ["Last 24 hours", "Outcome: Failed", "Any source", "Latency at least 1500 ms", "Prompt: employee-it-support", "Up to 20 results"]) {
    expect(applied.getByText(text)).toBeVisible();
  }
  expect(screen.getByText("2 set")).toBeVisible();
  expect(screen.getByLabelText("Minimum latency (ms)")).toHaveValue(1500);
});

it("puts the reference ID lookup first and explains what to ask the reporter for", async () => {
  vi.spyOn(adminApi, "searchTraces").mockResolvedValue(results);
  render(<TracesPage user={analyst} />);

  expect(screen.getByLabelText("Reference ID")).toBeVisible();
  expect(screen.getByText(/Ask the person who reported the problem for the reference ID only, never their message/)).toBeVisible();
  await screen.findByRole("table");
});

it("returns from a trace to the search the analyst had applied", async () => {
  window.history.replaceState(null, "", "/admin/traces?range=24h&outcome=failed");
  vi.spyOn(adminApi, "searchTraces").mockResolvedValue(results);
  const search = render(<TracesPage user={analyst} />);
  await screen.findByRole("table");
  search.unmount();

  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  expect(await screen.findByRole("link", { name: "Back to results" })).toHaveAttribute("href", "/admin/traces?range=24h&outcome=failed");
});

it("copies the full reference ID from the trace header", async () => {
  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Copy reference ID" }));
  expect(await navigator.clipboard.readText()).toBe(traceId);
  expect(screen.getByText("Complete stored trace")).toBeVisible();
});

it("moves between operations with the arrow keys and selects on Enter", async () => {
  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  const user = userEvent.setup();
  const operations = within(await screen.findByRole("list", { name: "Operations in this trace" }));
  const [first, second, third] = operations.getAllByRole("button");
  if (!first || !second || !third) throw new Error("Expected three operations.");

  first.focus();
  await user.keyboard("{ArrowDown}");
  expect(second).toHaveFocus();
  await user.keyboard("{End}");
  expect(third).toHaveFocus();
  await user.keyboard("{Home}");
  expect(first).toHaveFocus();
  await user.keyboard("{ArrowUp}");
  expect(first).toHaveFocus();

  await user.keyboard("{ArrowDown}{Enter}");
  expect(second).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("heading", { name: "Selected operation" })).toBeVisible();
});

it("states the failure at the top and keeps the exact historical version links", async () => {
  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId} user={analyst} />);

  expect(await screen.findByRole("heading", { name: "What happened" })).toBeVisible();
  expect(screen.getByText(/The configured timeout was 1 s\./)).toBeVisible();
  expect(screen.getByRole("link", { name: /Open prompt history/ })).toHaveAttribute("href", `/admin/prompts/employee-it-support?version=1&revisionId=${summary.prompt?.version_id}`);
  expect(screen.getByRole("link", { name: /Open configuration history/ })).toHaveAttribute("href", `/admin/configuration?version=2&revisionId=${detail.execution?.configuration.version_id}`);
});

it("keeps legacy trace details readable without inventing matching revision links", async () => {
  const execution = detail.execution;
  const prompt = execution?.prompt;
  if (!execution || !prompt) throw new Error("Missing execution fixture.");
  vi.spyOn(adminApi, "trace").mockResolvedValue({
    ...detail,
    execution: {
      ...execution, prompt: { ...prompt, version_id: null },
      configuration: { ...execution.configuration, version_id: null },
    },
  });
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  expect(await screen.findByText(/did not record a configuration revision ID/)).toBeVisible();
  expect(screen.getByText(/did not record a prompt revision ID/)).toBeVisible();
  expect(screen.queryByRole("link", { name: /Open (prompt|configuration) history/ })).not.toBeInTheDocument();
});
