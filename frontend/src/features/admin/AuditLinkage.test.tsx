import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { adminApi, type AuditEvent, type CurrentUser } from "@/features/admin/api";
import { AuditPage } from "@/features/admin/AuditPage";

const auditor: CurrentUser = {
  id: "auditor", username: "test.auditor", display_name: "Synthetic auditor", disabled: false,
  permissions: ["audit:read", "config:read", "prompts:read"], bundles: ["auditor"], expires_at: "2026-12-09T00:00:00Z",
};
const restore: AuditEvent = {
  id: "restore", actor_id: "admin", actor_username: "test.admin", action: "config.restored",
  target_type: "runtime_config_version", target_id: "revision", occurred_at: "2026-12-08T23:00:00Z",
  trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
  before: { version: 2, settings: { timeout_seconds: 1, max_output_tokens: 1024 } },
  after: { version: 3, settings: { timeout_seconds: 120, max_output_tokens: 512 }, restored_from_version: 1 },
  change_note: "Restore tested settings.", prompt: null,
};

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("opens already filtered when linked from the configuration history", async () => {
  window.history.replaceState(null, "", "/admin/audit?target=runtime_config_version&action=config.restored");
  const api = vi.spyOn(adminApi, "auditEvents").mockResolvedValue([restore]);
  render(<AuditPage user={auditor} />);

  expect(await screen.findByRole("button", { name: "View details" })).toBeVisible();
  const query = api.mock.calls[0]?.[0];
  expect(query?.get("target_type")).toBe("runtime_config_version");
  expect(query?.get("action")).toBe("config.restored");
  expect(screen.getByLabelText("Target type")).toHaveValue("runtime_config_version");
  expect(screen.getByLabelText("Action", { exact: true })).toHaveValue("config.restored");
});

it("ignores filter values in the address that the history does not define", async () => {
  window.history.replaceState(null, "", "/admin/audit?target=drop_table&action=<script>&actor=x&from=tomorrow");
  const api = vi.spyOn(adminApi, "auditEvents").mockResolvedValue([]);
  render(<AuditPage user={auditor} />);

  expect(await screen.findByText("No events match these filters.")).toBeVisible();
  const query = api.mock.calls[0]?.[0];
  expect(query?.has("target_type")).toBe(false);
  expect(query?.has("action")).toBe(false);
  expect(query?.has("actor")).toBe(false);
  expect(query?.has("start")).toBe(false);
});

it("keeps applied filters in the address so the view can be shared or reloaded", async () => {
  vi.spyOn(adminApi, "auditEvents").mockResolvedValue([]);
  render(<AuditPage user={auditor} />);
  const user = userEvent.setup();
  await screen.findByText("No events match these filters.");

  await user.type(screen.getByLabelText("Actor username"), "test.admin");
  await user.selectOptions(screen.getByLabelText("Target type"), "prompt_version");
  await user.click(screen.getByRole("button", { name: "Apply filters" }));

  expect(window.location.search).toBe("?actor=test.admin&target=prompt_version");
  await user.click(screen.getByRole("button", { name: "Reset filters" }));
  expect(window.location.search).toBe("");
});

it("states which recorded values changed and keeps every value in the table", async () => {
  vi.spyOn(adminApi, "auditEvents").mockResolvedValue([restore]);
  render(<AuditPage user={auditor} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "View details" }));

  const details = within(screen.getByRole("region", { name: "Event details" }));
  expect(details.getByText("4 recorded values changed:")).toBeVisible();
  expect(details.getByText("Request timeout (s): 1 → 120")).toBeVisible();
  expect(details.getByText("Maximum output tokens: 1024 → 512")).toBeVisible();
  expect(details.getByText("Restored from version: — → 1")).toBeVisible();
  const rows = details.getAllByRole("row");
  expect(rows).toHaveLength(1 + 4);
  for (const row of rows.slice(1)) expect(within(row).getAllByRole("cell")).toHaveLength(2);
  expect(details.getByRole("link", { name: "Open configuration history" })).toHaveAttribute("href", "/admin/configuration?version=3&revisionId=revision");
  expect(details.queryByRole("link", { name: "Open request trace" })).not.toBeInTheDocument();
});

it("offers the request trace only to someone who may read traces", async () => {
  vi.spyOn(adminApi, "auditEvents").mockResolvedValue([restore]);
  render(<AuditPage user={{ ...auditor, permissions: [...auditor.permissions, "traces:read"] }} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "View details" }));

  const details = within(screen.getByRole("region", { name: "Event details" }));
  expect(details.getByRole("link", { name: "Open request trace" })).toHaveAttribute("href", `/admin/traces/${restore.trace_id}`);
});
