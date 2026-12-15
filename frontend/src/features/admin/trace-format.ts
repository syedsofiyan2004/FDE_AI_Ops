import type {
  SpanCategory, TraceOutcome, TraceSearchQuery, TraceSource, TraceSpan,
} from "@/features/admin/contracts";

export const REFERENCE_ID = /^[0-9a-f]{32}$/;
const PROMPT_KEY = /^[a-z0-9][a-z0-9-]*[a-z0-9]$/;
const MAX_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;
const MAX_DURATION_MS = 3_600_000;

export const tracePath = (traceId: string) => `/admin/traces/${traceId}`;

export function normalizeReferenceId(value: string): string | null {
  const candidate = value.trim().toLowerCase();
  return REFERENCE_ID.test(candidate) ? candidate : null;
}

export const sourceLabels: Record<TraceSource, string> = {
  employee_assistant: "Reference application",
  admin_playground: "Playground",
};

export const categoryLabels: Record<SpanCategory, string> = {
  http_request: "API request",
  execution: "AI execution",
  prompt_lookup: "Prompt lookup",
  database: "Database query",
  model_call: "Model call",
  model_check: "Model availability check",
  model_generation: "Model generation",
  http_client: "Outbound HTTP call",
  internal: "Internal operation",
  knowledge_lookup: "Knowledge revision lookup",
  retrieval: "Knowledge retrieval",
  embedding: "Embedding (local model)",
  grounding: "Groundedness check",
};

const errorExplanations: Record<string, string> = {
  ai_backend_timeout: "The local model did not answer within the configured request timeout.",
  ai_backend_unavailable: "The local model service could not be reached.",
  ai_backend_invalid_response: "The local model returned a response the application could not use.",
  ai_model_not_permitted: "The configured model is not installed locally or is not permitted.",
  prompt_not_configured: "No active prompt version was available, so the application could not run.",
  prompt_version_not_found: "The requested prompt version does not exist.",
  internal_error: "An unexpected application error occurred.",
  knowledge_not_published: "The prompt uses a knowledge base that has no published revision.",
  knowledge_index_incomplete: "The knowledge revision was still being indexed by the embedding model.",
  knowledge_context_too_large: "The knowledge did not fit the configured context budget, so nothing was sent to the model.",
  knowledge_egress_not_permitted: "The operator has not allowed this knowledge base to be sent to the selected cloud model.",
  ai_context_exhausted: "The request filled the model's context window, so its answer was not used.",
  embedding_input_rejected: "The local embedding model rejected the input.",
};

export function explainError(code: string | null): string {
  if (code === null) return "The operation reported a failure without an error code.";
  return errorExplanations[code] ?? `The operation failed with error type ${code}.`;
}

export function formatDuration(ms: number): string {
  if (ms < 1) return `${ms.toFixed(2)} ms`;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
}

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
export const formatMoment = (value: string) => dateTime.format(new Date(value));

export function attributeText(value: TraceSpan["attributes"][number]["value"]): string {
  return Array.isArray(value) ? value.join(", ") : String(value);
}

export function operationName(span: TraceSpan): string {
  const path = span.attributes.find(({ key }) => key === "url.path")?.value;
  return typeof path === "string" ? `${span.name} ${path}` : span.name;
}

export const timeRanges = [
  { id: "15m", label: "Last 15 minutes", minutes: 15 },
  { id: "1h", label: "Last hour", minutes: 60 },
  { id: "6h", label: "Last 6 hours", minutes: 360 },
  { id: "24h", label: "Last 24 hours", minutes: 1440 },
  { id: "7d", label: "Last 7 days", minutes: 10_080 },
] as const;
export type RangeId = (typeof timeRanges)[number]["id"] | "custom";

export interface TraceFilters {
  range: RangeId;
  from: string;
  to: string;
  outcome: "" | TraceOutcome;
  source: "" | TraceSource;
  minDuration: string;
  maxDuration: string;
  promptKey: string;
  promptVersion: string;
  configVersion: string;
  limit: "20" | "50";
}

export const defaultFilters: TraceFilters = {
  range: "1h", from: "", to: "", outcome: "", source: "", minDuration: "", maxDuration: "",
  promptKey: "", promptVersion: "", configVersion: "", limit: "20",
};

const urlNames: Record<keyof TraceFilters, string> = {
  range: "range", from: "from", to: "to", outcome: "outcome", source: "source",
  minDuration: "min_ms", maxDuration: "max_ms", promptKey: "prompt", promptVersion: "prompt_version",
  configVersion: "config_version", limit: "limit",
};

export const outcomeLabels: Record<TraceOutcome, string> = {
  failed: "Failed", succeeded: "Succeeded", unknown: "Unknown",
};

function oneOf<T extends string>(value: string | null, allowed: readonly T[], fallback: T): T {
  return allowed.find((entry) => entry === value) ?? fallback;
}

export function filtersFromUrl(search: string): TraceFilters {
  const params = new URLSearchParams(search);
  const text = (field: keyof TraceFilters) => (params.get(urlNames[field]) ?? "").slice(0, 100);
  return {
    range: oneOf(params.get("range"), [...timeRanges.map(({ id }) => id), "custom"], "1h"),
    from: text("from"),
    to: text("to"),
    outcome: oneOf(params.get("outcome"), ["", "succeeded", "failed", "unknown"], ""),
    source: oneOf(params.get("source"), ["", "employee_assistant", "admin_playground"], ""),
    minDuration: text("minDuration"),
    maxDuration: text("maxDuration"),
    promptKey: text("promptKey"),
    promptVersion: text("promptVersion"),
    configVersion: text("configVersion"),
    limit: oneOf(params.get("limit"), ["20", "50"], "20"),
  };
}

export function filtersToUrl(filters: TraceFilters): string {
  const params = new URLSearchParams();
  for (const field of Object.keys(urlNames) as (keyof TraceFilters)[]) {
    if (filters[field] !== defaultFilters[field]) params.set(urlNames[field], filters[field]);
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** Filters that live in the collapsible "More filters" panel rather than the primary row. */
export function advancedFilterCount(filters: TraceFilters): number {
  return [filters.minDuration, filters.maxDuration, filters.promptKey, filters.promptVersion, filters.configVersion]
    .filter((value) => value.trim() !== "").length + (filters.limit !== defaultFilters.limit ? 1 : 0);
}

/** A plain-language list of the filters in force, so an applied value is never hidden in a closed panel. */
export function describeFilters(filters: TraceFilters): string[] {
  const parts: string[] = [];
  if (filters.range === "custom") {
    parts.push(`From ${filters.from.replace("T", " ") || "?"} to ${filters.to.replace("T", " ") || "?"}`);
  } else {
    parts.push(timeRanges.find(({ id }) => id === filters.range)?.label ?? "Last hour");
  }
  parts.push(filters.outcome ? `Outcome: ${outcomeLabels[filters.outcome]}` : "Any outcome");
  parts.push(filters.source ? `Source: ${sourceLabels[filters.source]}` : "Any source");
  if (filters.minDuration.trim()) parts.push(`Latency at least ${filters.minDuration.trim()} ms`);
  if (filters.maxDuration.trim()) parts.push(`Latency at most ${filters.maxDuration.trim()} ms`);
  if (filters.promptKey.trim()) parts.push(`Prompt: ${filters.promptKey.trim()}`);
  if (filters.promptVersion.trim()) parts.push(`Prompt version: v${filters.promptVersion.trim()}`);
  if (filters.configVersion.trim()) parts.push(`Configuration: v${filters.configVersion.trim()}`);
  parts.push(`Up to ${filters.limit} results`);
  return parts;
}

const SEARCH_KEY = "aiops.trace-search";

/** Remembers the last search (filter settings only, never content) so "Back to results" can restore it. */
export function rememberSearch(filters: TraceFilters): void {
  try {
    window.sessionStorage.setItem(SEARCH_KEY, filtersToUrl(filters));
  } catch {
    // Storage can be unavailable; the back link then opens the default search.
  }
}

export function resultsPath(): string {
  try {
    return `/admin/traces${filtersToUrl(filtersFromUrl(window.sessionStorage.getItem(SEARCH_KEY) ?? ""))}`;
  } catch {
    return "/admin/traces";
  }
}

function wholeNumber(value: string, min: number, max: number): number | null | undefined {
  if (!value.trim()) return undefined;
  const number = Number(value);
  return Number.isInteger(number) && number >= min && number <= max ? number : null;
}

export type BuiltQuery = { query: TraceSearchQuery } | { error: string };

export function buildQuery(filters: TraceFilters, now: Date): BuiltQuery {
  let start: Date;
  let end: Date;
  if (filters.range === "custom") {
    start = new Date(filters.from);
    end = new Date(filters.to);
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
      return { error: "Enter both the start and the end of the custom time range." };
    }
    if (start >= end) return { error: "The start of the time range must be before the end." };
    if (end.getTime() - start.getTime() > MAX_WINDOW_MS) {
      return { error: "The time range can cover at most 7 days, the period traces are kept." };
    }
  } else {
    const minutes = timeRanges.find(({ id }) => id === filters.range)?.minutes ?? 60;
    end = now;
    start = new Date(now.getTime() - minutes * 60_000);
  }
  const minDuration = wholeNumber(filters.minDuration, 0, MAX_DURATION_MS);
  const maxDuration = wholeNumber(filters.maxDuration, 0, MAX_DURATION_MS);
  if (minDuration === null || maxDuration === null) {
    return { error: "Latency limits must be whole milliseconds between 0 and 3,600,000." };
  }
  if (minDuration !== undefined && maxDuration !== undefined && minDuration > maxDuration) {
    return { error: "The minimum latency cannot be greater than the maximum latency." };
  }
  const promptKey = filters.promptKey.trim();
  if (promptKey && (promptKey.length > 100 || !PROMPT_KEY.test(promptKey))) {
    return { error: "Enter a prompt key such as business-policy-assistant." };
  }
  const promptVersion = wholeNumber(filters.promptVersion, 1, 2_147_483_647);
  const configVersion = wholeNumber(filters.configVersion, 1, 2_147_483_647);
  if (promptVersion === null || configVersion === null) {
    return { error: "Versions must be whole numbers of 1 or more." };
  }
  return {
    query: {
      start: start.toISOString(),
      end: end.toISOString(),
      limit: Number(filters.limit),
      ...(filters.outcome && { outcome: filters.outcome }),
      ...(filters.source && { source: filters.source }),
      ...(minDuration !== undefined && { min_duration_ms: minDuration }),
      ...(maxDuration !== undefined && { max_duration_ms: maxDuration }),
      ...(promptKey && { prompt_key: promptKey }),
      ...(promptVersion !== undefined && { prompt_version: promptVersion }),
      ...(configVersion !== undefined && { config_version: configVersion }),
    },
  };
}
