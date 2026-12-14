import type {
  AuditEvent, PlaygroundResult, RuntimeSettings, RuntimeVersion, TraceDetail, TraceSearchQuery, TraceSearchResult, Version,
} from "@/features/admin/contracts";

export type {
  AuditEvent, PlaygroundResult, RuntimeSettings, RuntimeVersion, TraceDetail, TraceSearchQuery, TraceSearchResult, Version,
} from "@/features/admin/contracts";

export type Bundle = "support_analyst" | "prompt_manager" | "auditor" | "administrator";
export type Permission =
  | "prompts:read" | "prompts:write" | "prompts:publish"
  | "playground:run" | "config:read" | "config:write"
  | "traces:read" | "audit:read" | "users:manage";

export interface Account {
  id: string;
  username: string;
  display_name: string;
  disabled: boolean;
  bundles: Bundle[];
}

export interface CurrentUser extends Account {
  permissions: Permission[];
  expires_at: string;
}

export interface Accounts {
  users: Account[];
  bundles: { id: Bundle; label: string; permissions: Permission[] }[];
}

export interface PromptSummary {
  id: string;
  key: string;
  name: string;
  description: string;
  active_version: number | null;
  latest_version: number | null;
  updated_at: string;
}

export class AdminApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly traceId: string | null,
    readonly code: string | null = null,
    readonly invalidFields: readonly string[] = [],
  ) {
    super(message);
  }
}

/** Dispatched on `window` when a signed-in request is refused with 401, so the workspace can ask for a new sign-in. */
export const SESSION_EXPIRED_EVENT = "aiops:session-expired";

function csrfToken(): string {
  return document.cookie.match(/(?:^|;\s*)aiops_csrf=([a-f0-9]{64})(?:;|$)/)?.[1] ?? "";
}

async function request<T>(path: string, method = "GET", data?: object): Promise<T> {
  const headers = new Headers({ Accept: "application/json" });
  if (method !== "GET" && path !== "/auth/login") headers.set("X-CSRF-Token", csrfToken());
  if (data !== undefined) headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method, headers, credentials: "same-origin", cache: "no-store",
      ...(data === undefined ? {} : { body: JSON.stringify(data) }),
    });
  } catch {
    throw new AdminApiError("Could not reach the workspace. Check the local service and retry.", 0, null);
  }
  if (response.status === 204) return undefined as T;
  if (response.status === 401 && !["/auth/login", "/auth/me", "/auth/logout"].includes(path)) {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
  }
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const error = typeof payload === "object" && payload !== null && "error" in payload
      ? payload.error : null;
    const message = typeof error === "object" && error !== null && "message" in error
      && typeof error.message === "string" ? error.message : "The request could not be completed.";
    const traceId = typeof error === "object" && error !== null && "trace_id" in error
      && typeof error.trace_id === "string" && /^[a-f0-9]{32}$/.test(error.trace_id)
      ? error.trace_id : null;
    const code = typeof error === "object" && error !== null && "code" in error
      && typeof error.code === "string" ? error.code : null;
    const details: unknown = typeof error === "object" && error !== null && "details" in error
      ? error.details : null;
    const invalidFields = Array.isArray(details) ? (details as unknown[]).flatMap((detail) => {
      if (typeof detail !== "object" || detail === null || !("loc" in detail) || !Array.isArray(detail.loc)) return [];
      const field: unknown = detail.loc.at(-1);
      return typeof field === "string" ? [field] : [];
    }) : [];
    throw new AdminApiError(message, response.status, traceId, code, invalidFields);
  }
  if (payload === null) throw new AdminApiError("The workspace returned an invalid response.", 0, null);
  return payload as T;
}

const versionsPath = (key: string) => `/admin/prompts/${encodeURIComponent(key)}/versions`;

export interface WorkspaceInfo {
  reference_prompt_key: string;
  deployment_mode: "research" | "customer";
}

export const adminApi = {
  me: () => request<CurrentUser>("/auth/me"),
  workspace: () => request<WorkspaceInfo>("/admin/workspace"),
  runtimeCurrent: () => request<RuntimeVersion>("/admin/runtime-config"),
  login: (username: string, password: string) =>
    request<CurrentUser>("/auth/login", "POST", { username, password }),
  logout: () => request<void>("/auth/logout", "POST"),
  prompts: () => request<PromptSummary[]>("/admin/prompts"),
  createPrompt: (data: { key: string; name: string; description: string }) =>
    request<PromptSummary>("/admin/prompts", "POST", data),
  versions: (key: string) => request<Version[]>(versionsPath(key)),
  createVersion: (key: string, system_prompt: string, change_note: string, source_version: number | null) =>
    request<Version>(versionsPath(key), "POST", { system_prompt, change_note, source_version }),
  publish: (key: string, version: number, change_note: string, expected_active_id: string | null) =>
    request<Version>(`${versionsPath(key)}/${version}/publish`, "POST", { change_note, expected_active_id }),
  accounts: () => request<Accounts>("/admin/users"),
  assignBundles: (id: string, bundles: Bundle[]) =>
    request<Account>(`/admin/users/${encodeURIComponent(id)}/bundles`, "PUT", { bundles }),
  runtimeHistory: () => request<RuntimeVersion[]>("/admin/runtime-config/versions"),
  localModels: () => request<{
    models: string[];
    ollama_available?: boolean;
    bedrock?: {
      model: string;
      models?: { id: string; label: string; routing: string; temperature_supported: boolean }[];
      region: string;
      max_output_tokens: number;
      max_timeout_seconds: number;
    };
  }>("/admin/models"),
  saveRuntime: (settings: RuntimeSettings, change_note: string, expected_version: number) =>
    request<RuntimeVersion>("/admin/runtime-config", "POST", { settings, change_note, expected_version }),
  restoreRuntime: (version: number, change_note: string, expected_version: number) =>
    request<RuntimeVersion>(`/admin/runtime-config/versions/${version}/restore`, "POST", { change_note, expected_version }),
  runPlayground: (prompt_key: string, prompt_version: number, message: string) =>
    request<PlaygroundResult>("/admin/playground", "POST", { prompt_key, prompt_version, message }),
  searchTraces: (query: TraceSearchQuery) => {
    const params = new URLSearchParams();
    for (const [name, value] of Object.entries(query)) {
      if (value !== undefined) params.set(name, String(value));
    }
    return request<TraceSearchResult>(`/admin/traces?${params.toString()}`);
  },
  trace: (traceId: string) => request<TraceDetail>(`/admin/traces/${encodeURIComponent(traceId)}`),
  auditEvents: (query: URLSearchParams) => request<AuditEvent[]>(`/admin/audit-events?${query}`),
};
