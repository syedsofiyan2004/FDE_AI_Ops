import type { RetrievalSettings, RuntimeProvider, RuntimeSettings } from "@/features/admin/contracts";

export const providerLabels: Record<RuntimeProvider, string> = {
  ollama: "Ollama",
  bedrock: "Amazon Bedrock",
};

/** The server's defaults for revisions saved before retrieval settings existed. */
export const defaultRetrieval: RetrievalSettings = {
  mode: "hybrid", top_k: 4, candidates: 20, min_similarity: 0.55, min_support: 0.6, max_context_chars: 8000,
};

/** Presentation labels for the runtime settings, in the order they are shown everywhere. */
export const settingFields: readonly { key: keyof RuntimeSettings; label: string }[] = [
  { key: "provider", label: "Provider" },
  { key: "model", label: "Model" },
  { key: "temperature", label: "Temperature" },
  { key: "max_output_tokens", label: "Maximum output tokens" },
  { key: "timeout_seconds", label: "Request timeout" },
  { key: "keep_alive", label: "Keep-alive" },
  { key: "context_window", label: "Context window" },
  { key: "seed", label: "Seed" },
  { key: "retrieval", label: "Grounded answers" },
];

export function formatSetting(key: keyof RuntimeSettings, settings: RuntimeSettings): string {
  switch (key) {
    case "provider": return providerLabels[settings.provider ?? "ollama"];
    case "timeout_seconds": return `${settings.timeout_seconds} s`;
    case "keep_alive": return settings.keep_alive === "-1" ? "Indefinite" : settings.keep_alive ?? "Not applicable";
    case "model": return settings.model;
    case "temperature": return settings.temperature === null ? "Model default" : String(settings.temperature);
    case "max_output_tokens": return String(settings.max_output_tokens);
    case "context_window": return settings.context_window ? `${settings.context_window.toLocaleString()} tokens` : "Not set (8,192 for knowledge)";
    case "seed": return settings.seed === null || settings.seed === undefined ? "Not set" : String(settings.seed);
    case "retrieval": {
      const value = settings.retrieval ?? defaultRetrieval;
      return `${value.mode === "hybrid" ? "Hybrid" : "Semantic"} search · ${value.top_k} passages · similarity ≥ ${value.min_similarity} · support ≥ ${value.min_support} · ${value.max_context_chars.toLocaleString()} characters`;
    }
  }
}

/** The settings whose stored values differ between two revisions. */
export function changedSettings(from: RuntimeSettings, to: RuntimeSettings): (keyof RuntimeSettings)[] {
  return settingFields.map(({ key }) => key).filter((key) => formatSetting(key, from) !== formatSetting(key, to));
}
