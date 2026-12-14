import type {
  AuditEvent, DocumentMediaType, DocumentVersion, DocumentVersionDetail, KnowledgeBaseSummary, KnowledgeChunk,
  KnowledgeChunkDetail, KnowledgeDocument, KnowledgeStrategy, PlaygroundResult, RevisionDetail, RevisionSummary,
  RuntimeSettings, RuntimeVersion, TraceDetail, TraceSearchQuery, TraceSearchResult, Version,
} from "@/features/admin/contracts";

export type {
  AuditEvent, DocumentVersion, DocumentVersionDetail, KnowledgeBaseSummary, KnowledgeChunk, KnowledgeDocument,
  PlaygroundResult, RevisionDetail, RevisionSummary, RuntimeSettings, RuntimeVersion, TraceDetail, TraceSearchQuery,
  TraceSearchResult, Version,
} from "@/features/admin/contracts";

export type Bundle = "support_analyst" | "prompt_manager" | "auditor" | "administrator";
export type Permission =
  | "prompts:read" | "prompts:write" | "prompts:publish"
  | "playground:run" | "config:read" | "config:write"
  | "traces:read" | "audit:read" | "users:manage"
  | "knowledge:read" | "knowledge:write" | "knowledge:approve" | "knowledge:publish";

export interface UploadDocument {
  document_key: string;
  title: string;
  media_type: DocumentMediaType;
  classification: "synthetic";
  effective_from: string;
  review_due: string | null;
  precedence: number;
  content?: string;
  content_base64?: string;
  change_note: string;
}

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
const basePath = (key: string) => `/admin/knowledge-bases/${encodeURIComponent(key)}`;
const documentPath = (key: string, document: string) => `${basePath(key)}/documents/${encodeURIComponent(document)}`;
const revisionPath = (key: string, version: number) => `${basePath(key)}/revisions/${version}`;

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
  createVersion: (
    key: string, system_prompt: string, change_note: string, source_version: number | null,
    knowledge: { base_key: string; strategy: KnowledgeStrategy } | null = null,
  ) => request<Version>(versionsPath(key), "POST", { system_prompt, change_note, source_version, knowledge }),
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
      models?: {
        id: string; label: string; routing: string; temperature_supported: boolean;
        knowledge_bases?: string[];
      }[];
      region: string;
      max_output_tokens: number;
      max_timeout_seconds: number;
    };
  }>("/admin/models"),
  saveRuntime: (settings: RuntimeSettings, change_note: string, expected_version: number) =>
    request<RuntimeVersion>("/admin/runtime-config", "POST", { settings, change_note, expected_version }),
  restoreRuntime: (version: number, change_note: string, expected_version: number) =>
    request<RuntimeVersion>(`/admin/runtime-config/versions/${version}/restore`, "POST", { change_note, expected_version }),
  runPlayground: (prompt_key: string, prompt_version: number, message: string, knowledge_revision: number | null = null) =>
    request<PlaygroundResult>("/admin/playground", "POST", {
      prompt_key, prompt_version, message, ...(knowledge_revision === null ? {} : { knowledge_revision }),
    }),
  knowledgeBases: () => request<KnowledgeBaseSummary[]>("/admin/knowledge-bases"),
  createKnowledgeBase: (data: { key: string; name: string; description: string }) =>
    request<KnowledgeBaseSummary>("/admin/knowledge-bases", "POST", data),
  knowledgeDocuments: (key: string) => request<KnowledgeDocument[]>(`${basePath(key)}/documents`),
  uploadDocument: (key: string, data: UploadDocument) =>
    request<DocumentVersion>(`${basePath(key)}/documents`, "POST", data),
  documentVersions: (key: string, document: string) =>
    request<DocumentVersion[]>(`${documentPath(key, document)}/versions`),
  documentVersion: (key: string, document: string, version: number) =>
    request<DocumentVersionDetail>(`${documentPath(key, document)}/versions/${version}`),
  documentChunks: (key: string, document: string, version: number) =>
    request<KnowledgeChunk[]>(`${documentPath(key, document)}/versions/${version}/chunks`),
  reprocessDocument: (key: string, document: string, version: number, change_note: string) =>
    request<DocumentVersion>(`${documentPath(key, document)}/versions/${version}/reprocess`, "POST", { change_note }),
  revokeDocument: (key: string, document: string, version: number, reason: string, change_note: string) =>
    request<DocumentVersion>(`${documentPath(key, document)}/versions/${version}/revoke`, "POST", { reason, change_note }),
  revisions: (key: string) => request<RevisionSummary[]>(`${basePath(key)}/revisions`),
  revision: (key: string, version: number) => request<RevisionDetail>(revisionPath(key, version)),
  createRevision: (key: string, source_version: number | null, change_note: string) =>
    request<RevisionSummary>(`${basePath(key)}/revisions`, "POST", { source_version, change_note }),
  setMember: (key: string, version: number, document: string, document_version: number) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/members/${encodeURIComponent(document)}`, "PUT", { document_version }),
  removeMember: (key: string, version: number, document: string) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/members/${encodeURIComponent(document)}`, "DELETE"),
  submitRevision: (key: string, version: number, change_note: string, acknowledged_findings: string[]) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/submit`, "POST", { change_note, acknowledged_findings }),
  withdrawRevision: (key: string, version: number, change_note: string) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/withdraw`, "POST", { change_note }),
  reviewRevision: (key: string, version: number, approve: boolean, manifest_sha256: string, note: string, evidence_trace_ids: string[]) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/${approve ? "approve" : "reject"}`, "POST", { manifest_sha256, note, evidence_trace_ids }),
  publishRevision: (key: string, version: number, expected_published_id: string | null, change_note: string) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/publish`, "POST", { expected_published_id, change_note }),
  restoreRevision: (key: string, version: number, expected_published_id: string | null, change_note: string) =>
    request<RevisionSummary>(`${revisionPath(key, version)}/restore`, "POST", { expected_published_id, change_note }),
  knowledgeChunk: (chunkId: string) => request<KnowledgeChunkDetail>(`/admin/knowledge/chunks/${encodeURIComponent(chunkId)}`),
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
