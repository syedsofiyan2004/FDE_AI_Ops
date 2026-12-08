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

export interface RuntimeSettings {
  model: string;
  temperature: number;
  max_output_tokens: number;
  timeout_seconds: number;
  keep_alive: string;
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
