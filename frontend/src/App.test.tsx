import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "@/App";
import { AdminApiError, adminApi } from "@/features/admin/api";

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("makes the admin workspace the primary entry point", async () => {
  vi.spyOn(adminApi, "me").mockRejectedValue(new AdminApiError("Sign in to continue.", 401, null));
  window.history.replaceState(null, "", "/");
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(window.location.pathname).toBe("/admin");
  expect(screen.getByRole("link", { name: /Reference Application/ })).toHaveAttribute("href", "/reference");
});

it("serves the reference application at /reference", () => {
  window.history.replaceState(null, "", "/reference");
  render(<App />);
  expect(screen.getByRole("heading", { level: 1, name: "Policy Assistant" })).toBeVisible();
});
