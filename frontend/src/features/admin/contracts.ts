export interface Version {
  id: string;
  version: number;
  status: "draft" | "active" | "archived";
  system_prompt: string;
  change_note: string;
  created_by: string;
  created_at: string;
  activated_at: string | null;
}

export type RuntimeProvider = "ollama" | "bedrock";

export interface RuntimeSettings {
  provider?: RuntimeProvider;
  model: string;
  temperature: number | null;
  max_output_tokens: number;
  timeout_seconds: number;
  keep_alive: string | null;
}

export interface RuntimeVersion {
  id: string;
  version: number;
  is_active: boolean;
  settings: RuntimeSettings;
  change_note: string;
  created_by: string | null;
  created_at: string;
  restored_from_version: number | null;
}

export interface AuditEvent {
  id: string;
  occurred_at: string;
  actor_id: string | null;
  actor_username: string | null;
  action: string;
  target_type: string;
  target_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  change_note: string | null;
  trace_id: string | null;
  prompt: { key: string; version: number | null } | null;
}

export type TraceSource = "employee_assistant" | "admin_playground";
export type TraceOutcome = "succeeded" | "failed" | "unknown";
export type SpanCategory =
  | "http_request" | "execution" | "prompt_lookup" | "database" | "model_call"
  | "model_check" | "model_generation" | "http_client" | "internal";
export type AttributeValue = string | number | boolean | (string | number | boolean)[];

export interface TracePromptReference {
  key: string;
  version: number | null;
  version_id: string | null;
}

export interface TraceSummary {
  trace_id: string;
  started_at: string;
  duration_ms: number;
  source: TraceSource | null;
  outcome: TraceOutcome;
  error_code: string | null;
  http_status: number | null;
  prompt: TracePromptReference | null;
  configuration_version: number | null;
  model: string | null;
  span_count: number;
  complete: boolean;
}

export interface TraceSearchQuery {
  start: string;
  end: string;
  limit: number;
  outcome?: TraceOutcome;
  source?: TraceSource;
  min_duration_ms?: number;
  max_duration_ms?: number;
  prompt_key?: string;
  prompt_version?: number;
  config_version?: number;
}

export interface TraceSearchResult {
  window_start: string;
  window_end: string;
  items: TraceSummary[];
  examined: number;
  limited: boolean;
}

export interface TraceSpan {
  span_id: string;
  parent_span_id: string | null;
  depth: number;
  name: string;
  category: SpanCategory;
  kind: "unspecified" | "internal" | "server" | "client" | "producer" | "consumer";
  start_offset_ms: number;
  duration_ms: number;
  self_time_ms: number;
  status: "unset" | "ok" | "error";
  error_code: string | null;
  orphan: boolean;
  attributes: { key: string; value: AttributeValue }[];
}

export interface TraceFinding {
  kind: "failure" | "recovered" | "bottleneck" | "cold_start" | "incomplete" | "not_an_execution";
  span_id: string | null;
  error_code: string | null;
  duration_ms: number | null;
  share: number | null;
  count: number | null;
  recent: boolean | null;
}

export interface TraceExecution {
  prompt: TracePromptReference | null;
  configuration: {
    version: number | null;
    version_id: string | null;
    model: string | null;
    temperature: number | null;
    max_output_tokens: number | null;
    timeout_seconds: number | null;
    keep_alive: string | null;
    provider?: RuntimeProvider | null;
  };
  response: {
    model: string | null;
    finish_reason: string | null;
    input_tokens: number | null;
    output_tokens: number | null;
  };
  timings: {
    total_ms: number;
    model_call_ms: number | null;
    model_load_ms: number | null;
    prompt_evaluation_ms: number | null;
    generation_ms: number | null;
    engine_overhead_ms: number | null;
  };
  history_messages: number | null;
}

export interface TraceDetail {
  summary: TraceSummary;
  service: { name: string | null; version: string | null; environment: string | null };
  execution: TraceExecution | null;
  spans: TraceSpan[];
  findings: TraceFinding[];
  truncated: boolean;
}

export interface PlaygroundResult {
  reply: string;
  prompt: { key: string; version: number };
  configuration: { version: number; settings: RuntimeSettings };
  channel: "admin_playground";
  model: string;
  finish_reason: string | null;
  usage: { input_tokens: number | null; output_tokens: number | null };
  latency_ms: number;
  trace_id: string;
}
