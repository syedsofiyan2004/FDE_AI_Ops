import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AdminApiError, adminApi, type CurrentUser, type PlaygroundResult, type PromptSummary, type RuntimeVersion, type Version } from "@/features/admin/api";
import { PlaygroundPage } from "@/features/admin/PlaygroundPage";
import { PromptDetailPage } from "@/features/admin/PromptsPage";

const TRACE = "0123456789abcdef0123456789abcdef";
const KEY = "employee-it-support";
const prompt: PromptSummary = {
  id: "p", key: KEY, name: "Employee IT support assistant", description: "", active_version: 1, latest_version: 2,
  updated_at: "2026-12-09T06:00:00Z",
};
const activeText = "Rules:\n- Keep answers short: at most five sentences.\nPolicy line.";
const versions: Version[] = [
  { id: "v2", version: 2, status: "draft", system_prompt: activeText.replace("five", "three"), change_note: "Shorter answers",
    created_by: "x", created_at: "2026-12-09T06:10:00Z", activated_at: null },
  { id: "v1", version: 1, status: "active", system_prompt: activeText, change_note: "Seed",
    created_by: "x", created_at: "2026-12-09T06:00:00Z", activated_at: "2026-12-09T06:00:00Z" },
];
const settings = { model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 512, timeout_seconds: 120, keep_alive: "10m" };
const config: RuntimeVersion = {
  id: "c7", version: 7, is_active: true, settings, change_note: "Restore", created_by: null,
  created_at: "2026-12-09T06:20:00Z", restored_from_version: 5,
};

function result(overrides: Partial<PlaygroundResult> = {}): PlaygroundResult {
  return {
    reply: "Raise a hardware ticket.", prompt: { key: KEY, version: 2 }, configuration: { version: 7, settings },
    channel: "admin_playground", model: settings.model, finish_reason: "stop",
    usage: { input_tokens: 455, output_tokens: 26 }, latency_ms: 2558, trace_id: TRACE, ...overrides,
  };
}

function person(permissions: CurrentUser["permissions"]): CurrentUser {
  return {
    id: "u", username: "synthetic", display_name: "Synthetic", disabled: false, bundles: [], permissions,
    expires_at: "2026-12-10T00:00:00Z",
  };
}

beforeEach(() => {
  vi.spyOn(adminApi, "prompts").mockResolvedValue([prompt]);
  vi.spyOn(adminApi, "versions").mockResolvedValue(versions);
  window.history.replaceState(null, "", "/admin/playground");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("opens the playground on the prompt and saved version chosen on the Prompts page", async () => {
  window.history.replaceState(null, "", `/admin/playground?prompt=${KEY}&version=2`);
  render(<PlaygroundPage />);

  expect(await screen.findByLabelText("Prompt version")).toHaveValue("2");
  expect(screen.getByLabelText("Prompt", { exact: true })).toHaveValue(KEY);
  expect(screen.getByText("Draft selected")).toBeVisible();
});

it("says a linked version does not exist instead of quietly testing a different one", async () => {
  window.history.replaceState(null, "", `/admin/playground?prompt=${KEY}&version=9`);
  render(<PlaygroundPage />);
  const user = userEvent.setup();

  expect(await screen.findByRole("heading", { name: "Playground" })).toBeVisible();
  expect(await screen.findByText("Version 9 was not found")).toBeVisible();
  expect(screen.getByLabelText("Prompt version")).toHaveValue("");
  await user.type(screen.getByLabelText("Test message"), "A synthetic question");
  expect(screen.getByRole("button", { name: "Run test" })).toBeDisabled();
});

it("says a linked prompt does not exist", async () => {
  window.history.replaceState(null, "", "/admin/playground?prompt=missing-key&version=1");
  render(<PlaygroundPage />);

  expect(await screen.findByText("Prompt “missing-key” was not found")).toBeVisible();
  expect(await screen.findByLabelText("Prompt", { exact: true })).toHaveValue("");
});

it("shows the active runtime configuration before a run, only to someone allowed to read it", async () => {
  const current = vi.spyOn(adminApi, "runtimeCurrent").mockResolvedValue(config);
  const { unmount } = render(<PlaygroundPage canReadConfig />);

  expect(await screen.findByText(/v7 · qwen2\.5:1\.5b · temperature 0\.2/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Review active runtime settings" })).toHaveAttribute("href", "/admin/configuration");
  unmount();

  current.mockClear();
  render(<PlaygroundPage />);
  expect(await screen.findByText(/applied when the test runs/)).toBeVisible();
  expect(current).not.toHaveBeenCalled();
});

it("treats a reply cut off at the output limit as incomplete, not as a failed execution", async () => {
  window.history.replaceState(null, "", `/admin/playground?prompt=${KEY}&version=2`);
  vi.spyOn(adminApi, "runPlayground").mockResolvedValue(result({ finish_reason: "length" }));
  render(<PlaygroundPage />);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Test message"), "A synthetic question");
  await user.click(screen.getByRole("button", { name: "Run test" }));

  expect(await screen.findByText("The reply was cut off")).toBeVisible();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByText("length")).toBeVisible();
});

it("keeps a finished run as it was, and says so, when another version is selected afterwards", async () => {
  window.history.replaceState(null, "", `/admin/playground?prompt=${KEY}&version=2`);
  vi.spyOn(adminApi, "runPlayground").mockResolvedValue(result());
  render(<PlaygroundPage />);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Test message"), "A synthetic question");
  await user.click(screen.getByRole("button", { name: "Run test" }));
  expect(await screen.findByText(/Prompt v2 · Configuration v7/)).toBeVisible();

  await user.selectOptions(screen.getByLabelText("Prompt version"), "1");

  expect(screen.getByText(/Prompt v2 · Configuration v7/)).toBeVisible();
  expect(screen.getByText("Raise a hardware ticket.")).toBeVisible();
  expect(screen.getByText(/This is the result of an earlier run of prompt v2/)).toBeVisible();
});

it("links a failed run to its trace for someone who may read traces, and not otherwise", async () => {
  window.history.replaceState(null, "", `/admin/playground?prompt=${KEY}&version=1`);
  vi.spyOn(adminApi, "runPlayground")
    .mockRejectedValue(new AdminApiError("The local model did not answer in time.", 504, TRACE, "ai_backend_timeout"));
  const { unmount } = render(<PlaygroundPage canInspectTraces />);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Test message"), "A synthetic question");
  await user.click(screen.getByRole("button", { name: "Run test" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(TRACE);
  expect(screen.getByRole("link", { name: "Open trace" })).toHaveAttribute("href", `/admin/traces/${TRACE}`);
  unmount();

  render(<PlaygroundPage />);
  await user.type(await screen.findByLabelText("Test message"), "A synthetic question");
  await user.click(screen.getByRole("button", { name: "Run test" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(TRACE);
  expect(screen.queryByRole("link", { name: "Open trace" })).not.toBeInTheDocument();
});

it("shows a manager how a draft differs from the active version and offers to test it", async () => {
  const manager = person(["prompts:read", "prompts:write", "prompts:publish", "playground:run"]);
  render(<PromptDetailPage promptKey={KEY} user={manager} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Version 2 draft" }));
  expect(window.location.search).toBe("?version=2&revisionId=v2");
  expect(screen.getByText("In use: v1")).toBeVisible();
  expect(screen.getByRole("button", { name: "Test in Playground" })).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Compare with active" }));
  expect(screen.getByRole("heading", { name: "Compare versions" })).toBeVisible();
  expect(screen.getByLabelText("First version")).toHaveValue("1");
  expect(screen.getByLabelText("Second version")).toHaveValue("2");
  expect(screen.getByText(/Lines only in the first version: 1\. Lines only in the second version: 1\./)).toBeVisible();
});

it("asks a second reviewer to publish a draft, but lets its author roll back to an approved version", async () => {
  const [draft, active] = versions as [Version, Version];
  vi.mocked(adminApi.versions).mockResolvedValue([
    { ...draft, created_by: "u" },
    { ...active, created_by: "u" },
    { ...active, id: "v0", version: 0, status: "archived", created_by: "u", activated_at: "2026-12-08T06:00:00Z" },
  ]);
  const author = person(["prompts:read", "prompts:write", "prompts:publish", "playground:run"]);
  const { unmount } = render(<PromptDetailPage promptKey={KEY} user={author} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Version 2 draft" }));
  expect(screen.getByText(/by you/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Publish version" })).not.toBeInTheDocument();
  expect(screen.getByText("Needs a second reviewer")).toBeVisible();
  expect(screen.getByRole("button", { name: "Test in Playground" })).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Version 0 archived" }));
  expect(screen.getByRole("button", { name: "Roll back" })).toBeVisible();
  expect(screen.queryByText("Needs a second reviewer")).not.toBeInTheDocument();
  unmount();

  render(<PromptDetailPage promptKey={KEY} user={{ ...author, id: "reviewer" }} />);
  await user.click(await screen.findByRole("button", { name: "Version 2 draft" }));
  expect(screen.getByRole("button", { name: "Publish version" })).toBeVisible();
  expect(screen.queryByText("Needs a second reviewer")).not.toBeInTheDocument();
});

it("shows the server's refusal when a draft's author tries to publish it", async () => {
  vi.spyOn(adminApi, "publish").mockRejectedValue(
    new AdminApiError("A draft must be published by someone other than its author.", 403, TRACE, "prompt_self_publish_forbidden"));
  window.history.replaceState(null, "", `/admin/prompts/${KEY}?version=2&revisionId=v2`);
  render(<PromptDetailPage promptKey={KEY} user={person(["prompts:read", "prompts:publish"])} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Publish version" }));
  await user.type(screen.getByLabelText("Change note"), "Synthetic note.");
  await user.click(screen.getByRole("button", { name: "Confirm publication" }));
  expect(await screen.findByText(/someone other than its author/)).toBeVisible();
  expect(screen.queryByText(/is now active/)).not.toBeInTheDocument();
});

it("hides the playground shortcut from someone who may not run tests", async () => {
  render(<PromptDetailPage promptKey={KEY} user={person(["prompts:read"])} />);
  await screen.findByRole("button", { name: "Version 2 draft" });
  expect(screen.queryByRole("button", { name: "Test in Playground" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Publish version" })).not.toBeInTheDocument();
});

it.each(["?version=6", "?version=1&revisionId=foreign-registry"])(
  "never selects or offers actions for a different prompt revision for %s", async (query) => {
    window.history.replaceState(null, "", `/admin/prompts/${KEY}${query}`);
    render(<PromptDetailPage promptKey={KEY} user={person(["prompts:read", "prompts:write", "prompts:publish"])} />);
    expect(await screen.findByText(/requested prompt revision is missing or does not match/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Version 1 active" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByRole("button", { name: "Copy to draft" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Publish version" })).not.toBeInTheDocument();
  },
);

it("requires a fresh confirmation after the expected active prompt changes", async () => {
  const [draft, active] = versions as [Version, Version];
  const newActive: Version = { ...active, id: "v3", version: 3 };
  vi.mocked(adminApi.versions).mockResolvedValueOnce(versions)
    .mockResolvedValueOnce([newActive, draft, { ...active, status: "archived" }]);
  const publish = vi.spyOn(adminApi, "publish")
    .mockRejectedValueOnce(new AdminApiError("The active version changed.", 409, TRACE, "prompt_active_changed"))
    .mockResolvedValueOnce({ ...draft, status: "active" });
  window.history.replaceState(null, "", `/admin/prompts/${KEY}?version=2&revisionId=v2`);
  render(<PromptDetailPage promptKey={KEY} user={person(["prompts:read", "prompts:publish"])} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Publish version" }));
  await user.type(screen.getByLabelText("Change note"), "Synthetic confirmation.");
  await user.click(screen.getByRole("button", { name: "Confirm publication" }));
  expect(publish).toHaveBeenLastCalledWith(KEY, 2, "Synthetic confirmation.", "v1");
  await user.click(await screen.findByRole("button", { name: "Reload prompt history" }));
  expect(await screen.findByText(/Version 3 is now active/)).toBeVisible();
  expect(publish).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button", { name: "Publish version" }));
  await user.type(screen.getByLabelText("Change note"), "Synthetic fresh confirmation.");
  await user.click(screen.getByRole("button", { name: "Confirm publication" }));
  expect(publish).toHaveBeenLastCalledWith(KEY, 2, "Synthetic fresh confirmation.", "v3");
});

it("spells out what publishing changes and requires a note before it can be confirmed", async () => {
  const publish = vi.spyOn(adminApi, "publish");
  render(<PromptDetailPage promptKey={KEY} user={person(["prompts:read", "prompts:publish"])} />);
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Version 2 draft" }));
  await user.click(screen.getByRole("button", { name: "Publish version" }));
  const dialog = within(screen.getByRole("dialog"));

  expect(dialog.getByText("Version 2 will replace version 1 as the active version.")).toBeVisible();
  expect(dialog.getByText("Not approved for unrestricted use")).toBeVisible();
  expect(dialog.getByRole("button", { name: "Confirm publication" })).toBeDisabled();

  await user.click(dialog.getByRole("button", { name: "Cancel" }));
  expect(publish).not.toHaveBeenCalled();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});
