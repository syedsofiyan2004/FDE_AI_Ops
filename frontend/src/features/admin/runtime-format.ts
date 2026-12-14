import type { RuntimeProvider, RuntimeSettings } from "@/features/admin/contracts";

export const providerLabels: Record<RuntimeProvider, string> = {
  ollama: "Ollama",
  bedrock: "Amazon Bedrock",
};

/** Presentation labels for the runtime settings, in the order they are shown everywhere. */
export const settingFields: readonly { key: keyof RuntimeSettings; label: string }[] = [
  { key: "provider", label: "Provider" },
  { key: "model", label: "Model" },
  { key: "temperature", label: "Temperature" },
  { key: "max_output_tokens", label: "Maximum output tokens" },
  { key: "timeout_seconds", label: "Request timeout" },
  { key: "keep_alive", label: "Keep-alive" },
];

export function formatSetting(key: keyof RuntimeSettings, settings: RuntimeSettings): string {
  switch (key) {
    case "provider": return providerLabels[settings.provider ?? "ollama"];
    case "timeout_seconds": return `${settings.timeout_seconds} s`;
    case "keep_alive": return settings.keep_alive === "-1" ? "Indefinite" : settings.keep_alive ?? "Not applicable";
    case "model": return settings.model;
    case "temperature": return settings.temperature === null ? "Model default" : String(settings.temperature);
    case "max_output_tokens": return String(settings.max_output_tokens);
  }
}

/** The settings whose stored values differ between two revisions. */
export function changedSettings(from: RuntimeSettings, to: RuntimeSettings): (keyof RuntimeSettings)[] {
  return settingFields.map(({ key }) => key).filter((key) => formatSetting(key, from) !== formatSetting(key, to));
}
