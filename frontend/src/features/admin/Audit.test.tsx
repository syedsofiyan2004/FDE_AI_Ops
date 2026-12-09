import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { adminApi, type AuditEvent, type CurrentUser } from "@/features/admin/api";
import { AuditPage } from "@/features/admin/AuditPage";

const auditor: CurrentUser = {
  id: "auditor", username: "test.auditor", display_name: "Synthetic auditor", disabled: false,
  permissions: ["audit:read", "config:read", "prompts:read"], bundles: ["auditor"],
  expires_at: "2026-12-09T00:00:00Z",
};
const event: AuditEvent = {
  id: "restore", actor_id: "admin", actor_username: "test.admin",
  action: "config.restored", target_type: "runtime_config_version", target_id: "revision",
  occurred_at: "2026-12-08T23:00:00Z", trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
  before: { version: 2, settings: { timeout_seconds: 1 } },
  after: { version: 3, settings: { timeout_seconds: 120 }, restored_from_version: 1 },
  change_note: "Restore tested settings.", prompt: null,
};

afterEach(() => { vi.restoreAllMocks(); });

it("filters by actor and action and only links to permitted details", async () => {
  const api = vi.spyOn(adminApi, "auditEvents").mockImplementation((query) =>
    Promise.resolve(query.has("actor") ? [event] : []));
  const user = userEvent.setup();
  render(<AuditPage user={auditor} />);
  expect(await screen.findByText("No events match these filters.")).toBeVisible();
  await user.type(screen.getByLabelText("Actor username"), "test.admin");
  await user.selectOptions(screen.getByLabelText("Action", { exact: true }), "config.restored");
  await user.click(screen.getByRole("button", { name: "Apply filters" }));
  await user.click(await screen.findByRole("button", { name: "View details" }));
  const details = within(screen.getByRole("region", { name: "Event details" }));
  expect(details.getByText("Restore tested settings.")).toBeVisible();
  expect(details.getByRole("link", { name: "Open configuration history" })).toHaveAttribute("href", "/admin/configuration?version=3&revisionId=revision");
  expect(details.queryByRole("link", { name: "Open request trace" })).not.toBeInTheDocument();
  const query = api.mock.lastCall?.[0];
  expect(query?.get("actor")).toBe("test.admin");
  expect(query?.get("action")).toBe("config.restored");
  expect(details.getByRole("rowheader", { name: "Request timeout (s)" })).toBeVisible();
  expect(details.getByRole("cell", { name: "120" })).toBeVisible();
});

it("uses the last visible event as the cursor and lets the user return to newest", async () => {
  const newest = Array.from({ length: 26 }, (_, index) => ({ ...event, id: `page-${index}` }));
  const api = vi.spyOn(adminApi, "auditEvents").mockImplementation((query) =>
    Promise.resolve(query.has("before_id") ? [event] : newest));
  const user = userEvent.setup();
  render(<AuditPage user={auditor} />);
  await user.click(await screen.findByRole("button", { name: "Older events" }));
  expect(api.mock.lastCall?.[0].get("before_id")).toBe("page-24");
  await user.click(await screen.findByRole("button", { name: "Newest events" }));
  expect(await screen.findByRole("button", { name: "Older events" })).toBeVisible();
  expect(api.mock.lastCall?.[0].get("before_id")).toBeNull();
});
