import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import {
  AdminApiError, SESSION_EXPIRED_EVENT, adminApi, type Bundle, type CurrentUser, type Permission,
} from "@/features/admin/api";
import { AdminWorkspace } from "@/features/admin/AdminWorkspace";

const bundlePermissions: Record<Bundle, Permission[]> = {
  support_analyst: ["traces:read", "prompts:read", "config:read"],
  prompt_manager: ["prompts:read", "prompts:write", "prompts:publish", "playground:run", "traces:read", "config:read"],
  auditor: ["audit:read", "prompts:read", "config:read"],
  administrator: ["prompts:read", "prompts:write", "prompts:publish", "playground:run", "config:read", "config:write",
    "traces:read", "audit:read", "users:manage"],
};

function account(bundles: Bundle[]): CurrentUser {
  const permissions = [...new Set(bundles.flatMap((bundle) => bundlePermissions[bundle]))];
  return {
    id: "u1", username: "synthetic.user", display_name: "Synthetic User", disabled: false, bundles, permissions,
    expires_at: "2026-12-10T00:00:00Z",
  };
}

function openAt(path: string) {
  window.history.replaceState(null, "", path);
}

const navigation = () => within(screen.getByRole("navigation", { name: "Workspace sections" }));
const linkNames = () => navigation().getAllByRole("link").map((link) => (link.textContent ?? "").trim());

beforeEach(() => {
  vi.spyOn(adminApi, "prompts").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
  openAt("/");
});

it("shows an administrator every section, grouped, with the role visible and the landing page marked current", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account(["administrator"]));
  openAt("/admin");
  render(<AdminWorkspace />);

  expect(await screen.findByRole("heading", { name: "Prompts" })).toBeVisible();
  await waitFor(() => expect(document.title).toBe("Prompts · ResolveIT Admin Centre"));
  expect(linkNames()).toEqual(["Prompts", "Playground", "Configuration", "Traces", "Audit history", "User access"]);
  for (const group of ["Manage", "Investigate", "Govern"]) expect(navigation().getByText(group)).toBeVisible();
  expect(navigation().getByRole("link", { name: "Prompts" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByText("Administrator")).toBeVisible();
  expect(screen.getByText("Synthetic User")).toBeVisible();
  expect(screen.getByRole("button", { name: "Sign out" })).toBeVisible();
  expect(screen.getByRole("link", { name: /ResolveIT Assistant/ })).toHaveAttribute("href", "/");
});

it.each([
  ["support_analyst", ["Prompts", "Configuration", "Traces"]],
  ["prompt_manager", ["Prompts", "Playground", "Configuration", "Traces"]],
  ["auditor", ["Prompts", "Configuration", "Audit history"]],
] as const)("shows %s only the sections their permissions allow", async (bundle, expected) => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account([bundle]));
  openAt("/admin");
  render(<AdminWorkspace />);
  await screen.findByRole("heading", { name: "Prompts" });
  expect(linkNames()).toEqual(expected);
});

it("explains an account with no bundles instead of showing an empty workspace", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account([]));
  openAt("/admin");
  render(<AdminWorkspace />);

  expect(await screen.findByRole("heading", { name: "No section available" })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "Workspace sections" })).not.toBeInTheDocument();
  expect(screen.getByText("No access assigned")).toBeVisible();
});

it("refuses a direct link to a section the account cannot use, without loading its data", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account(["support_analyst"]));
  const accounts = vi.spyOn(adminApi, "accounts");
  openAt("/admin/users");
  render(<AdminWorkspace />);

  expect(await screen.findByRole("heading", { name: "Access not available" })).toBeVisible();
  expect(screen.getByText(/does not include permission for User access/)).toBeVisible();
  expect(accounts).not.toHaveBeenCalled();
  expect(navigation().getAllByRole("link").some((link) => link.getAttribute("aria-current") === "page")).toBe(false);
  expect(screen.getByRole("link", { name: "Open Prompts" })).toHaveAttribute("href", "/admin/prompts");
});

it("says so when an address is not part of the workspace", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account(["administrator"]));
  openAt("/admin/nowhere");
  render(<AdminWorkspace />);
  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
});

it("asks for a new sign-in, and says why, when a request reports the session has ended", async () => {
  const me = vi.spyOn(adminApi, "me")
    .mockResolvedValueOnce(account(["administrator"]))
    .mockRejectedValue(new AdminApiError("Sign in to continue.", 401, null, "authentication_required"));
  openAt("/admin");
  render(<AdminWorkspace />);
  await screen.findByRole("heading", { name: "Prompts" });

  act(() => { window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT)); });

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(screen.getByText("Your session has ended")).toBeVisible();
  expect(me).toHaveBeenCalledTimes(2);
});

it("wraps Tab and Shift+Tab inside the open drawer", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account(["administrator"]));
  openAt("/admin");
  render(<AdminWorkspace />);
  await screen.findByRole("heading", { name: "Prompts" });
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Open menu" }));

  const drawer = within(screen.getByRole("dialog", { name: "Workspace menu" }));
  const closeButton = drawer.getByRole("button", { name: "Close menu" });
  const lastLink = drawer.getAllByRole("link").at(-1);
  expect(closeButton).toHaveFocus();
  await user.tab({ shift: true });
  expect(lastLink).toHaveFocus();
  await user.tab();
  expect(closeButton).toHaveFocus();
});

it("opens the navigation as a labelled drawer and returns focus to the menu button when it closes", async () => {
  vi.spyOn(adminApi, "me").mockResolvedValue(account(["administrator"]));
  openAt("/admin");
  render(<AdminWorkspace />);
  await screen.findByRole("heading", { name: "Prompts" });
  const user = userEvent.setup();
  const opener = screen.getByRole("button", { name: "Open menu" });

  await user.click(opener);
  const drawer = screen.getByRole("dialog", { name: "Workspace menu" });
  expect(within(drawer).getAllByRole("link").map((link) => (link.textContent ?? "").trim())).toContain("Traces");
  expect(drawer).toHaveAttribute("aria-modal", "true");

  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog", { name: "Workspace menu" })).not.toBeInTheDocument();
  expect(opener).toHaveFocus();
});
