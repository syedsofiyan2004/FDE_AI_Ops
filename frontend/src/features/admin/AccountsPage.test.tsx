import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { adminApi, type Accounts, type CurrentUser } from "@/features/admin/api";
import { AccountsPage } from "@/features/admin/AccountsPage";

const admin: CurrentUser = {
  id: "a1", username: "synthetic.admin", display_name: "Synthetic Admin", disabled: false, bundles: ["administrator"],
  permissions: ["users:manage"], expires_at: "2026-12-10T00:00:00Z",
};
const data: Accounts = {
  users: [
    { id: "a1", username: "synthetic.admin", display_name: "Synthetic Admin", disabled: false, bundles: ["administrator"] },
    { id: "u2", username: "synthetic.reader", display_name: "Synthetic Reader", disabled: false, bundles: ["auditor"] },
    { id: "u3", username: "synthetic.none", display_name: "Synthetic None", disabled: false, bundles: [] },
  ],
  bundles: [
    { id: "auditor", label: "Auditor", permissions: ["audit:read", "config:read", "prompts:read"] },
    { id: "support_analyst", label: "Support analyst", permissions: ["config:read", "prompts:read", "traces:read"] },
    { id: "administrator", label: "Administrator", permissions: ["audit:read", "config:read", "config:write", "prompts:read", "traces:read", "users:manage"] },
  ],
};

afterEach(() => {
  vi.restoreAllMocks();
});

it("lists each account's bundles and effective permissions, and says accounts come from the command line", async () => {
  vi.spyOn(adminApi, "accounts").mockResolvedValue(data);
  render(<AccountsPage user={admin} />);

  expect(await screen.findByText(/Accounts are created from the command line/)).toBeVisible();
  const reader = within(screen.getByRole("row", { name: /synthetic\.reader/ }));
  expect(reader.getByText("Auditor")).toBeVisible();
  expect(reader.getByText("3 permissions")).toBeVisible();
  const none = within(screen.getByRole("row", { name: /synthetic\.none/ }));
  expect(none.getByText("No access assigned")).toBeVisible();
  expect(none.getByText("None")).toBeVisible();
  expect(screen.queryByRole("button", { name: /Create|Invite|Reset password/i })).not.toBeInTheDocument();
});

it("previews the combined permissions before access is saved", async () => {
  vi.spyOn(adminApi, "accounts").mockResolvedValue(data);
  const assign = vi.spyOn(adminApi, "assignBundles");
  render(<AccountsPage user={admin} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Edit access for Synthetic Reader" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByText("After saving: 3 permissions")).toBeVisible();

  await user.click(dialog.getByRole("checkbox", { name: /Support analyst/ }));
  expect(dialog.getByText("After saving: 4 permissions")).toBeVisible();
  expect(dialog.getByText(/traces:read/, { selector: "p.break-words" })).toBeVisible();

  await user.click(dialog.getByRole("button", { name: "Cancel" }));
  expect(assign).not.toHaveBeenCalled();
});

it("warns when an administrator edits their own account", async () => {
  vi.spyOn(adminApi, "accounts").mockResolvedValue(data);
  render(<AccountsPage user={admin} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Edit access for Synthetic Admin" }));
  expect(within(screen.getByRole("dialog")).getByText(/You are editing your own account/)).toBeVisible();
});
