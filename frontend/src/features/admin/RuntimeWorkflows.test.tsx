import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { AdminApiError, adminApi, type RuntimeVersion } from "@/features/admin/api";
import { ConfigurationPage } from "@/features/admin/ConfigurationPage";
import { PlaygroundPage } from "@/features/admin/PlaygroundPage";
import { defaultRetrieval } from "@/features/admin/runtime-format";

// Saving carries the grounded-answer settings forward instead of silently resetting them.
const carried = { context_window: null, seed: null, retrieval: defaultRetrieval };

const initial: RuntimeVersion = {
  id: "initial", version: 1, is_active: true,
  settings: { model: "qwen2.5:1.5b", temperature: 0.2, max_output_tokens: 96, timeout_seconds: 120, keep_alive: "10m" },
  change_note: "Initial configuration", created_by: null, created_at: "2026-12-08T10:00:00Z",
  restored_from_version: null,
};
const draft = {
  id: "draft", version: 2, status: "draft" as const, system_prompt: "Synthetic draft.",
  change_note: "", created_by: "synthetic", created_at: initial.created_at, activated_at: null,
};
const traceId = "0123456789abcdef0123456789abcdef";

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("shows configuration history without mutation controls for a reader", async () => {
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue([{ ...initial, version: 2, id: "next" },
    { ...initial, is_active: false }]);
  render(<ConfigurationPage canWrite={false} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Version 1" }));
  expect(screen.getByRole("heading", { name: "Saved settings · v1" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Edit settings" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Restore settings" })).not.toBeInTheDocument();
});

it("saves an installed model and restores a historical revision with a required note", async () => {
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue([initial]);
  vi.spyOn(adminApi, "localModels").mockResolvedValue({ models: [initial.settings.model, "another:1b"] });
  const settings = { ...initial.settings, model: "another:1b", max_output_tokens: 128 };
  const save = vi.spyOn(adminApi, "saveRuntime").mockResolvedValue({
    ...initial, id: "new", version: 2, settings,
  });
  const restore = vi.spyOn(adminApi, "restoreRuntime").mockResolvedValue({
    ...initial, id: "restore", version: 3, restored_from_version: 1,
  });
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Edit settings" }));
  const dialog = within(screen.getByRole("dialog"));
  const model = await dialog.findByLabelText("Local model");
  await user.selectOptions(model, "another:1b");
  const outputLimit = dialog.getByLabelText("Maximum output tokens");
  await user.clear(outputLimit);
  await user.type(outputLimit, "128");
  expect(dialog.getByRole("button", { name: "Save configuration" })).toBeDisabled();
  await user.type(dialog.getByLabelText("Change note"), "  Synthetic change  ");
  await user.click(dialog.getByRole("button", { name: "Save configuration" }));
  expect(save).toHaveBeenCalledWith({ ...settings, ...carried }, "Synthetic change", 1);
  expect(await screen.findByText("Configuration version 2 is now active.")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Version 1" }));
  await user.click(screen.getByRole("button", { name: "Restore settings" }));
  const confirmation = within(screen.getByRole("dialog"));
  expect(confirmation.getByText(/The published prompt and policy text do not change/)).toBeVisible();
  expect(confirmation.getByRole("button", { name: "Confirm restore" })).toBeDisabled();
  await user.type(confirmation.getByLabelText("Change note"), "Synthetic restore");
  await user.click(confirmation.getByRole("button", { name: "Confirm restore" }));
  expect(restore).toHaveBeenCalledWith(1, "Synthetic restore", 2);
  expect(await screen.findByRole("heading", { name: "Current settings · v3" })).toBeVisible();
});

it("shows a revision conflict without forgetting the change note or reporting a save", async () => {
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue([initial]);
  vi.spyOn(adminApi, "localModels").mockResolvedValue({ models: [initial.settings.model] });
  vi.spyOn(adminApi, "saveRuntime").mockRejectedValue(new AdminApiError("Configuration has changed.", 409, traceId));
  render(<ConfigurationPage canWrite />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Edit settings" }));
  await screen.findByLabelText("Local model");
  await user.type(screen.getByLabelText("Change note"), "Keep this note");
  await user.click(screen.getByRole("button", { name: "Save configuration" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(traceId);
  expect(screen.getByLabelText("Change note")).toHaveValue("Keep this note");
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.getByRole("heading", { name: "Current settings · v1" })).toBeVisible();
});

it("selects the regional Bedrock trial model with provider-specific settings and restores Ollama", async () => {
  const localBedrockModel = "mistral.ministral-3-8b-instruct";
  const model = "in.anthropic.claude-sonnet-5";
  vi.spyOn(adminApi, "runtimeHistory").mockResolvedValue([initial]);
  vi.spyOn(adminApi, "localModels").mockResolvedValue({
    models: [initial.settings.model],
    bedrock: {
      model: localBedrockModel, region: "ap-south-1", max_output_tokens: 256, max_timeout_seconds: 60,
      models: [
        {
          id: localBedrockModel, label: "Ministral 3 8B", routing: "Mumbai only", temperature_supported: true,
          knowledge_bases: ["evaluation-policies"],
        },
        { id: model, label: "Claude Sonnet 5", routing: "India", temperature_supported: false },
        { id: "global.anthropic.claude-sonnet-4-6", label: "Claude Sonnet 4.6", routing: "Global", temperature_supported: true },
        { id: "apac.amazon.nova-lite-v1:0", label: "Amazon Nova Lite", routing: "Asia-Pacific", temperature_supported: true },
      ],
    },
  });
  const settings = {
    provider: "bedrock" as const, model, keep_alive: null,
    temperature: null, max_output_tokens: 96, timeout_seconds: 60,
  };
  const save = vi.spyOn(adminApi, "saveRuntime").mockResolvedValue({
    ...initial, id: "bedrock", version: 2, settings,
  });
  const restore = vi.spyOn(adminApi, "restoreRuntime").mockResolvedValue({
    ...initial, id: "restored", version: 3, restored_from_version: 1,
  });
  const user = userEvent.setup();
  render(<ConfigurationPage canWrite />);
  await user.click(await screen.findByRole("button", { name: "Edit settings" }));
  const dialog = within(screen.getByRole("dialog"));
  const provider = await dialog.findByLabelText("Provider");
  expect(provider).toHaveValue("ollama");
  await user.selectOptions(provider, "bedrock");
  expect(dialog.getByLabelText("Bedrock model")).toHaveValue(localBedrockModel);
  expect(dialog.getByText(/Knowledge excerpts allowed for evaluation-policies/)).toBeVisible();
  await user.selectOptions(dialog.getByLabelText("Bedrock model"), model);
  expect(dialog.getByLabelText("Bedrock model")).toHaveValue(model);
  expect(dialog.getByText("Inference routing · India")).toBeVisible();
  expect(dialog.getByText(/Knowledge excerpts are not authorized for this model/)).toBeVisible();
  expect(dialog.queryByLabelText("Temperature")).not.toBeInTheDocument();
  expect(dialog.queryByLabelText("Keep-alive")).not.toBeInTheDocument();
  expect(dialog.getByText(/ap-south-1.*Synthetic data only/)).toBeVisible();
  await user.type(dialog.getByLabelText("Change note"), "Enable the synthetic Bedrock trial");
  await user.click(dialog.getByRole("button", { name: "Save configuration" }));
  expect(save).toHaveBeenCalledWith({ ...settings, ...carried }, "Enable the synthetic Bedrock trial", 1);
  expect(await screen.findByRole("heading", { name: "Current settings · v2" })).toBeVisible();
  expect(screen.getByText("Amazon Bedrock")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Version 1" }));
  await user.click(screen.getByRole("button", { name: "Restore settings" }));
  const confirmation = within(screen.getByRole("dialog"));
  await user.type(confirmation.getByLabelText("Change note"), "Restore Ollama");
  await user.click(confirmation.getByRole("button", { name: "Confirm restore" }));
  expect(restore).toHaveBeenCalledWith(1, "Restore Ollama", 2);
  expect(await screen.findByText("Ollama")).toBeVisible();
});

it("runs a selected draft with one trimmed message and renders a plain-text reply and actual versions", async () => {
  vi.spyOn(adminApi, "prompts").mockResolvedValue([{
    id: "prompt", key: "employee-it-support", name: "Employee IT support", description: "",
    active_version: 1, latest_version: 2, updated_at: initial.created_at,
  }]);
  vi.spyOn(adminApi, "versions").mockResolvedValue([draft, { ...draft, id: "live", version: 1, status: "active" }]);
  const run = vi.spyOn(adminApi, "runPlayground").mockResolvedValue({
    reply: "<strong>**Synthetic reply** [TE-06]</strong>", prompt: { key: "employee-it-support", version: 2 },
    configuration: { version: 4, settings: initial.settings }, channel: "admin_playground",
    model: initial.settings.model, finish_reason: null, usage: { input_tokens: 10, output_tokens: 4 },
    latency_ms: 246, trace_id: traceId,
  });
  render(<PlaygroundPage />);
  const user = userEvent.setup();
  await user.selectOptions(await screen.findByLabelText("Prompt", { exact: true }), "employee-it-support");
  const versions = await screen.findByLabelText("Prompt version");
  expect(versions).toHaveValue("1");
  await user.selectOptions(versions, "2");
  const button = screen.getByRole("button", { name: "Run test" });
  expect(button).toBeDisabled();
  await user.type(screen.getByLabelText("Test message"), "  Synthetic question  ");
  await user.click(button);
  expect(run).toHaveBeenCalledWith("employee-it-support", 2, "Synthetic question", null);
  expect(await screen.findByText("<strong>Synthetic reply [TE-06]</strong>")).toBeVisible();
  expect(screen.getByText(/Prompt v2 · Configuration v4/)).toBeVisible();
  expect(screen.getByText(traceId)).toBeVisible();
});
