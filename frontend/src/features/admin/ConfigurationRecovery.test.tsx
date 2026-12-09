import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AdminApiError, adminApi, type RuntimeSettings, type RuntimeVersion } from "@/features/admin/api";
import { ConfigurationPage } from "@/features/admin/ConfigurationPage";

const working: RuntimeSettings = { model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 512, timeout_seconds: 120, keep_alive: "10m" };
const drill: RuntimeSettings = { ...working, max_output_tokens: 1024, timeout_seconds: 1 };
const entry = (version: number, settings: RuntimeSettings, extra: Partial<RuntimeVersion> = {}): RuntimeVersion => ({
  id: `c${version}`, version, is_active: false, settings, change_note: `Note for v${version}`, created_by: null,
  created_at: `2026-12-09T0${version}:00:00Z`, restored_from_version: null, ...extra,
});
const history = [
  entry(3, working, { is_active: true, restored_from_version: 1, change_note: "Restore the last working settings." }),
  entry(2, drill, { change_note: "Synthetic recovery drill: set a one-second timeout." }),
  entry(1, working, { change_note: "Initial configuration" }),
];

beforeEach(() => {
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue(history);
  window.history.replaceState(null, "", "/admin/configuration");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("compares a historical revision with the active settings and says what restoring would do", async () => {
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();

  expect(await screen.findByRole("heading", { name: "Current settings · v3" })).toBeVisible();
  expect(screen.getByText("Active now")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Version 2" }));

  expect(screen.getByRole("heading", { name: "Saved settings · v2" })).toBeVisible();
  expect(window.location.search).toBe("?version=2&revisionId=c2");
  expect(screen.getByText("Active is v3")).toBeVisible();
  const timeout = within(screen.getByRole("row", { name: /Request timeout/ }));
  expect(timeout.getByText("1 s")).toBeVisible();
  expect(timeout.getByText("120 s")).toBeVisible();
  expect(timeout.getByText("Differs")).toBeVisible();
  expect(within(screen.getByRole("row", { name: /Model/ })).getByText("Same")).toBeVisible();
  expect(screen.getByText(/copies these values into a new active revision \(v4\)/)).toBeVisible();
});

it("marks the active revision and shows each revision's note in the history", async () => {
  render(<ConfigurationPage canWrite />);
  const active = await screen.findByRole("button", { name: "Version 3 Active" });
  expect(active).toHaveAttribute("aria-pressed", "true");
  expect(active).toHaveAccessibleDescription(/Restore the last working settings\. · Restored from v1/);
  expect(screen.getByRole("button", { name: "Version 2" })).toHaveAccessibleDescription(/one-second timeout/);
});

it.each(["?version=6", "?version=3&revisionId=foreign-registry"])(
  "never selects or offers to mutate a different revision for %s", async (query) => {
    window.history.replaceState(null, "", `/admin/configuration${query}`);
    render(<ConfigurationPage canWrite />);
    expect(await screen.findByText(/requested configuration revision is missing or does not match/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Version 3 Active" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByRole("button", { name: "Edit settings" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Restore settings" })).not.toBeInTheDocument();
  },
);

it("shows what a restore changes before it is confirmed, and writes nothing when cancelled", async () => {
  const restore = vi.spyOn(adminApi, "restoreRuntime");
  window.history.replaceState(null, "", "/admin/configuration?version=2&revisionId=c2");
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Restore settings" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByRole("columnheader", { name: "Active now (v3)" })).toBeVisible();
  expect(dialog.getByRole("columnheader", { name: "After restore (new v4)" })).toBeVisible();
  expect(dialog.getByText(/2 settings change\./)).toBeVisible();
  expect(dialog.getByText(/Version 2 and the rest of the history are kept/)).toBeVisible();
  expect(dialog.getByRole("button", { name: "Confirm restore" })).toBeDisabled();

  await user.click(dialog.getByRole("button", { name: "Cancel" }));
  expect(restore).not.toHaveBeenCalled();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("reviews the exact before and after values while editing, and saves nothing when cancelled", async () => {
  vi.spyOn(adminApi, "localModels").mockResolvedValue({ models: [working.model] });
  const save = vi.spyOn(adminApi, "saveRuntime");
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Edit settings" }));
  const dialog = within(screen.getByRole("dialog"));
  const review = within(await dialog.findByRole("region", { name: "Review before saving" }));
  expect(review.getByText("No setting differs from the active v3 yet.")).toBeVisible();

  const tokens = dialog.getByLabelText("Maximum output tokens");
  await user.clear(tokens);
  await user.type(tokens, "128");
  expect(review.getByText(/Maximum output tokens:/)).toHaveTextContent("Maximum output tokens: 512 → 128");
  expect(review.getByText(/Saving creates version 4/)).toBeVisible();

  await user.click(dialog.getByRole("button", { name: "Cancel" }));
  expect(save).not.toHaveBeenCalled();
});

it("recovers from a stale edit with one action that reloads the history", async () => {
  const load = vi.spyOn(adminApi, "runtimeHistory");
  vi.spyOn(adminApi, "localModels").mockResolvedValue({ models: [working.model] });
  vi.spyOn(adminApi, "saveRuntime").mockRejectedValue(
    new AdminApiError("Configuration has changed.", 409, "0123456789abcdef0123456789abcdef", "configuration_conflict"));
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Edit settings" }));
  await user.type(await screen.findByLabelText("Change note"), "Stale attempt");
  await user.click(screen.getByRole("button", { name: "Save configuration" }));
  expect(await screen.findByText(/Another change was saved first, so nothing was written/)).toBeVisible();
  expect(load).toHaveBeenCalledTimes(1);

  await user.click(screen.getByRole("button", { name: "Reload history" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(load).toHaveBeenCalledTimes(2);
});

it("links to the configuration audit trail only for someone who may read audit history", async () => {
  const { unmount } = render(<ConfigurationPage canWrite={false} canReadAudit />);
  const link = await screen.findByRole("link", { name: "View configuration audit events" });
  expect(link).toHaveAttribute("href", "/admin/audit?target=runtime_config_version");
  unmount();

  render(<ConfigurationPage canWrite={false} />);
  await screen.findByRole("heading", { name: "Current settings · v3" });
  expect(screen.queryByRole("link", { name: "View configuration audit events" })).not.toBeInTheDocument();
});
