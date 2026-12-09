import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AdminApiError, adminApi, type CurrentUser, type TraceDetail, type TraceSearchResult } from "@/features/admin/api";
import { ConfigurationPage } from "@/features/admin/ConfigurationPage";
import type { TraceSpan, TraceSummary } from "@/features/admin/contracts";
import { TraceDetailPage } from "@/features/admin/TraceDetailPage";
import { TracesPage } from "@/features/admin/TracesPage";

const traceId = "4bf92f3577b34da6a3ce929d0e0e4736";
const otherId = "0af7651916cd43dd8448eb211c80319c";
const analyst: CurrentUser = {
  id: "analyst", username: "synthetic.analyst", display_name: "Synthetic Analyst", disabled: false,
  bundles: ["support_analyst"], permissions: ["prompts:read", "config:read", "traces:read"],
  expires_at: "2026-12-08T18:00:00Z",
};
const tracesOnly: CurrentUser = { ...analyst, permissions: ["traces:read"] };

const summary: TraceSummary = {
  trace_id: traceId, started_at: "2026-12-08T06:00:00Z", duration_ms: 1698, source: "employee_assistant",
  outcome: "failed", error_code: "ai_backend_timeout", http_status: 504,
  prompt: { key: "employee-it-support", version: 2, version_id: "f1c737df-d669-46e5-bdc2-be62885e2416" },
  configuration_version: 3, model: "qwen2.5:1.5b", span_count: 3, complete: true,
};

function span(overrides: Partial<TraceSpan>): TraceSpan {
  return {
    span_id: "0000000000000001", parent_span_id: null, depth: 0, name: "POST /api/v1/assistant/messages",
    category: "http_request", kind: "server", start_offset_ms: 0, duration_ms: 1700, self_time_ms: 2,
    status: "error", error_code: null, orphan: false, attributes: [], ...overrides,
  };
}

const detail: TraceDetail = {
  summary,
  service: { name: "aiops-hub-api", version: "0.1.0", environment: "local" },
  execution: {
    prompt: summary.prompt,
    configuration: { version: 3, version_id: "dbbe2221-9af0-4314-939b-30b78f691a5f", model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 512, timeout_seconds: 1, keep_alive: "10m" },
    response: { model: null, finish_reason: null, input_tokens: null, output_tokens: null },
    timings: { total_ms: 1698, model_call_ms: 1680, model_load_ms: null, prompt_evaluation_ms: null, generation_ms: null, engine_overhead_ms: 18 },
    history_messages: 0,
  },
  spans: [
    span({}),
    span({
      span_id: "0000000000000002", parent_span_id: "0000000000000001", depth: 1, name: "ai_engine.execute",
      category: "execution", kind: "internal", start_offset_ms: 1, duration_ms: 1698, self_time_ms: 18,
      error_code: "ai_backend_timeout",
    }),
    span({
      span_id: "0000000000000003", parent_span_id: "0000000000000002", depth: 2, name: "chat qwen2.5:1.5b",
      category: "model_call", kind: "client", start_offset_ms: 10, duration_ms: 1680, self_time_ms: 1680,
      error_code: "ai_backend_timeout",
      attributes: [
        { key: "gen_ai.request.model", value: "qwen2.5:1.5b" },
        { key: "server.address", value: "<b>host.docker.internal</b>" },
      ],
    }),
  ],
  findings: [
    { kind: "failure", span_id: "0000000000000003", error_code: "ai_backend_timeout", duration_ms: null, share: null, count: null, recent: null },
    { kind: "bottleneck", span_id: "0000000000000003", error_code: null, duration_ms: 1680, share: 0.9882, count: null, recent: null },
  ],
  truncated: false,
};

const results: TraceSearchResult = {
  window_start: "2026-12-08T05:00:00Z", window_end: "2026-12-08T06:00:00Z", examined: 2, limited: false,
  items: [
    summary,
    { ...summary, trace_id: otherId, source: "admin_playground", outcome: "succeeded", error_code: null, http_status: 200, complete: false },
  ],
};

function first<T>(items: readonly T[]): T {
  const [item] = items;
  if (item === undefined) throw new Error("expected at least one item");
  return item;
}

beforeEach(() => {
  window.history.replaceState(null, "", "/admin/traces");
});

afterEach(() => {
  vi.restoreAllMocks();
});

it("reports recovered operations without calling the execution a failure", async () => {
  const child = first(detail.spans.slice(2));
  vi.spyOn(adminApi, "trace").mockResolvedValue({
    ...detail, summary: { ...summary, outcome: "succeeded", http_status: 200, error_code: null },
    findings: [{ ...first(detail.findings), kind: "recovered", span_id: child.span_id, count: 1 }],
  });
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  expect(await screen.findByRole("heading", { name: "Successful execution" })).toBeVisible();
  expect(screen.getByText("One or more operations reported errors, but the request still succeeded.")).toBeVisible();
});

it("searches the last hour by default and lists executions with their source and outcome", async () => {
  vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
  const search = vi.spyOn(adminApi, "searchTraces").mockResolvedValue(results);
  render(<TracesPage user={analyst} />);

  const table = within(await screen.findByRole("table"));
  const [query] = first(search.mock.calls);
  expect(Date.parse(query.end) - Date.parse(query.start)).toBe(60 * 60 * 1000);
  expect(query).toMatchObject({ limit: 20 });
  expect(query).not.toHaveProperty("outcome");
  expect(table.getByText("ResolveIT Assistant")).toBeVisible();
  expect(table.getByText("Admin playground")).toBeVisible();
  expect(table.getByText("Failed")).toBeVisible();
  expect(table.getByText("ai_backend_timeout")).toBeVisible();
  expect(table.getByText("Partial trace")).toBeVisible();
  expect(table.getByRole("link", { name: traceId })).toHaveAttribute("href", `/admin/traces/${traceId}`);
  expect(screen.getByText(/Showing 2 of 2 examined executions/)).toBeVisible();
});

it("applies filters, keeps them in the address and validates them before searching", async () => {
  const prompts = vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
  const search = vi.spyOn(adminApi, "searchTraces").mockResolvedValue({ ...results, items: [] });
  render(<TracesPage user={tracesOnly} />);
  const user = userEvent.setup();
  await screen.findByText("No executions match these filters.");

  await user.selectOptions(screen.getByLabelText("Outcome"), "failed");
  await user.selectOptions(screen.getByLabelText("Execution source"), "admin_playground");
  await user.type(screen.getByLabelText("Minimum latency (ms)"), "1500");
  await user.type(screen.getByLabelText("Maximum latency (ms)"), "900");
  await user.click(screen.getByRole("button", { name: "Search" }));
  expect(screen.getByRole("alert")).toHaveTextContent("minimum latency cannot be greater");
  expect(search).toHaveBeenCalledTimes(1);

  await user.clear(screen.getByLabelText("Maximum latency (ms)"));
  await user.type(screen.getByLabelText("Prompt key"), "employee-it-support");
  await user.type(screen.getByLabelText("Prompt version"), "2");
  await user.type(screen.getByLabelText("Configuration version"), "3");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByText("No executions match these filters.");
  expect(search).toHaveBeenLastCalledWith(expect.objectContaining({
    outcome: "failed", source: "admin_playground", min_duration_ms: 1500,
    prompt_key: "employee-it-support", prompt_version: 2, config_version: 3,
  }));
  expect(window.location.search).toContain("outcome=failed");
  expect(window.location.search).toContain("source=admin_playground");
  expect(prompts).not.toHaveBeenCalled();
});

it("reads filters from the address and rejects an invalid reference ID", async () => {
  window.history.replaceState(null, "", "/admin/traces?outcome=failed&range=24h&limit=50");
  vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
  const search = vi.spyOn(adminApi, "searchTraces").mockResolvedValue({ ...results, limited: true });
  render(<TracesPage user={analyst} />);
  const user = userEvent.setup();

  expect(await screen.findByText(/More executions may match/)).toBeVisible();
  const [query] = first(search.mock.calls);
  expect(query).toMatchObject({ outcome: "failed", limit: 50 });
  expect(Date.parse(query.end) - Date.parse(query.start)).toBe(24 * 60 * 60 * 1000);
  await user.type(screen.getByLabelText("Reference ID"), "not-a-reference");
  await user.click(screen.getByRole("button", { name: "Open trace" }));
  expect(screen.getByText(/Enter the 32-character reference ID/)).toBeVisible();
});

it("shows that trace data is unavailable instead of an empty result", async () => {
  vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
  const search = vi.spyOn(adminApi, "searchTraces")
    .mockRejectedValueOnce(new AdminApiError("Trace data is unavailable because the trace store cannot be reached. No trace data is shown.", 503, otherId, "trace_store_unavailable"))
    .mockResolvedValueOnce(results);
  render(<TracesPage user={analyst} />);
  const user = userEvent.setup();

  expect(await screen.findByRole("alert")).toHaveTextContent("trace store cannot be reached");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(screen.queryByText("No executions match these filters.")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("table")).toBeVisible();
  expect(search).toHaveBeenCalledTimes(2);
});

it("explains a failed execution and lets the analyst inspect each operation", async () => {
  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId.toUpperCase()} user={analyst} />);
  const user = userEvent.setup();

  expect(await screen.findByRole("heading", { name: "Failed execution" })).toBeVisible();
  expect(adminApi.trace).toHaveBeenCalledWith(traceId);
  expect(screen.getByText(/Model call failed\. The local model did not answer within the configured request timeout\. The configured timeout was 1 s\./)).toBeVisible();
  expect(screen.getByText(/Most time was spent in model call \(chat qwen2\.5:1\.5b\)/)).toBeVisible();
  expect(screen.getByRole("link", { name: /Open prompt history/ })).toHaveAttribute("href", `/admin/prompts/employee-it-support?version=2&revisionId=${summary.prompt?.version_id}`);
  expect(screen.getByRole("link", { name: /Open configuration history/ })).toHaveAttribute("href", `/admin/configuration?version=3&revisionId=${detail.execution?.configuration.version_id}`);

  const operations = within(screen.getByRole("list", { name: "Operations in this trace" }));
  expect(operations.getAllByRole("button")).toHaveLength(3);
  expect(operations.getByRole("button", { name: /Model call/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("<b>host.docker.internal</b>")).toBeVisible();

  await user.click(operations.getByRole("button", { name: /AI execution/ }));
  expect(operations.getByRole("button", { name: /AI execution/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("No metadata was recorded for this operation.")).toBeVisible();
  await user.click(first(screen.getAllByRole("button", { name: "Show operation" })));
  expect(operations.getByRole("button", { name: /Model call/ })).toHaveFocus();
});

it("hides history links the user cannot open", async () => {
  vi.spyOn(adminApi, "trace").mockResolvedValue(detail);
  render(<TraceDetailPage traceId={traceId} user={tracesOnly} />);

  expect(await screen.findByRole("heading", { name: "Versions used" })).toBeVisible();
  expect(screen.queryByRole("link", { name: /Open prompt history/ })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: /Open configuration history/ })).not.toBeInTheDocument();
});

it("explains partial and missing traces and refreshes on request", async () => {
  const partial: TraceDetail = {
    ...detail,
    summary: { ...summary, complete: false },
    spans: detail.spans.slice(1).map((entry, index) => ({ ...entry, orphan: index === 0, depth: index })),
    findings: [{ kind: "incomplete", span_id: null, error_code: null, duration_ms: null, share: null, count: 1, recent: true }],
  };
  const load = vi.spyOn(adminApi, "trace")
    .mockRejectedValueOnce(new AdminApiError("No trace was found for this reference ID. It may still be arriving, so wait a few seconds and try again, or it may be older than the 7-day retention period.", 404, otherId, "trace_not_found"))
    .mockResolvedValueOnce(partial)
    .mockResolvedValueOnce(detail);
  render(<TraceDetailPage traceId={traceId} user={analyst} />);
  const user = userEvent.setup();

  expect(await screen.findByRole("heading", { name: "Trace not found" })).toBeVisible();
  expect(screen.getByText(/It may still be arriving/)).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("This trace is still arriving")).toBeVisible();
  expect(screen.getByText("Parent operation missing")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Refresh trace" }));
  expect(await screen.findByRole("heading", { name: "Failed execution" })).toBeVisible();
  expect(screen.queryByText("This trace is still arriving")).not.toBeInTheDocument();
  expect(load).toHaveBeenCalledTimes(3);
});

it("does not request a malformed reference ID", () => {
  const load = vi.spyOn(adminApi, "trace");
  render(<TraceDetailPage traceId="../../admin" user={analyst} />);

  expect(screen.getByRole("heading", { name: "Reference ID not recognised" })).toBeVisible();
  expect(load).not.toHaveBeenCalled();
});

it("opens the configuration revision linked from a trace", async () => {
  window.history.replaceState(null, "", "/admin/configuration?version=1");
  const settings = { model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 96, timeout_seconds: 120, keep_alive: "10m" };
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue([
    { id: "b", version: 2, is_active: true, settings, change_note: "Current", created_by: null, created_at: "2026-12-08T10:00:00Z", restored_from_version: null },
    { id: "a", version: 1, is_active: false, settings, change_note: "Initial", created_by: null, created_at: "2026-12-08T09:00:00Z", restored_from_version: null },
  ]);
  render(<ConfigurationPage canWrite={false} />);

  expect(await screen.findByRole("heading", { name: "Saved settings · v1" })).toBeVisible();
});
