export type KnowledgeStrategy = "full_context" | "retrieval";

export interface KnowledgeBinding {
  base_id: string;
  base_key: string | null;
  strategy: KnowledgeStrategy;
}

export interface Version {
  id: string;
  version: number;
  status: "draft" | "active" | "archived";
  system_prompt: string;
  change_note: string;
  created_by: string;
  created_at: string;
  activated_at: string | null;
  knowledge?: KnowledgeBinding | null;
}

export type RuntimeProvider = "ollama" | "bedrock";

export interface RetrievalSettings {
  mode: "dense" | "hybrid";
  top_k: number;
  candidates: number;
  min_similarity: number;
  min_support: number;
  max_context_chars: number;
}

export interface RuntimeSettings {
  provider?: RuntimeProvider;
  model: string;
  temperature: number | null;
  max_output_tokens: number;
  timeout_seconds: number;
  keep_alive: string | null;
  context_window?: number | null;
  seed?: number | null;
  retrieval?: RetrievalSettings;
}

export type RevisionStatus = "draft" | "in_review" | "approved" | "published" | "superseded" | "rejected" | "withdrawn";
export type DocumentMediaType =
  | "text/markdown" | "text/plain" | "application/pdf"
  | "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

export interface KnowledgeBaseSummary {
  id: string;
  key: string;
  name: string;
  description: string;
  published_revision: number | null;
  published_revision_id: string | null;
  latest_revision: number | null;
  documents: number;
  awaiting_review: number;
  revoked_in_published: number;
  created_at: string;
  updated_at: string;
}

export interface FindingSummary { count: number; lines?: number[] }

export interface DocumentVersion {
  id: string;
  document_key: string;
  version: number;
  title: string;
  media_type: DocumentMediaType;
  classification: string;
  state: "processing" | "ready" | "failed";
  failure_code: string | null;
  source_bytes: number;
  original_sha256: string;
  normalized_sha256: string;
  effective_from: string;
  review_due: string | null;
  precedence: number;
  chunk_count: number;
  findings: Record<string, FindingSummary>;
  change_note: string;
  created_by: string;
  created_at: string;
  processed_at: string | null;
  ingest_trace_id: string | null;
  revoked: boolean;
  revoked_at: string | null;
  revocation_reason: string | null;
}

export interface DocumentVersionDetail extends DocumentVersion { text: string }

export interface KnowledgeDocument {
  id: string;
  document_key: string;
  latest: DocumentVersion;
  versions: number;
}

export interface KnowledgeChunk {
  id: string;
  ordinal: number;
  section_path: string;
  section_ref: string | null;
  char_start: number;
  char_end: number;
  content: string;
  content_sha256: string;
  embedded: boolean;
}

export interface KnowledgeChunkDetail extends KnowledgeChunk {
  document_key: string;
  document_title: string;
  document_version: number;
  document_version_id: string;
  knowledge_base_key: string;
  revoked: boolean;
  revisions: number[];
}

export interface RevisionSummary {
  id: string;
  version: number;
  status: RevisionStatus;
  source_version: number | null;
  change_note: string;
  created_by: string;
  created_at: string;
  submitted_at: string | null;
  published_at: string | null;
  manifest_sha256: string | null;
  document_count: number;
}

export interface RevisionMember {
  document_id: string;
  document_key: string;
  document_version_id: string;
  document_version: number;
  title: string;
  effective_from: string;
  precedence: number;
  chunk_count: number;
  revoked: boolean;
  findings: Record<string, FindingSummary>;
}

export interface RevisionDetail extends RevisionSummary {
  members: RevisionMember[];
  contributors: { user_id: string; username: string | null; reason: string }[];
  review: {
    reviewer_id: string; reviewer_username: string | null; decision: "approved" | "rejected";
    note: string; manifest_sha256: string; evidence_trace_ids: string[]; created_at: string;
  } | null;
  base_published_revision_id: string | null;
  base_published_version: number | null;
  published_by: string | null;
  embedding_complete: boolean;
  duplicate_section_refs: string[];
  revoked_members: number;
}

export type GroundingStatus = "verified" | "partially_verified" | "unverified" | "abstained" | "suppressed";

export interface SourceReference {
  label: string;
  number: number;
  document_title: string;
  document_version: number;
  section: string;
  effective_from: string;
  excerpt: string;
}

export interface GroundingSummary {
  status: GroundingStatus;
  knowledge_revision: number;
  sources: SourceReference[];
  related_sections: SourceReference[];
  unverified_labels: string[];
}

export interface PlaygroundKnowledge {
  status: GroundingStatus;
  reasons: string[];
  knowledge: {
    base_key: string; revision: number; revision_id: string; status: string;
    strategy: KnowledgeStrategy; retrieval_mode: "dense" | "hybrid" | null;
  };
  passages: {
    label: string; chunk_id: string; document_version_id: string; document_key: string; document_title: string;
    document_version: number; section: string; effective_from: string; content_sha256: string;
    similarity: number | null; dense_rank: number | null; lexical_rank: number | null; excerpt: string;
  }[];
  citations: { label: string; origin: "model" | "matched"; supported: boolean; support: number | null; chunk_id: string }[];
  invalid_labels: string[];
  unsupported_figures: string[];
  withheld_reply: string | null;
  best_similarity: number | null;
  min_similarity: number | null;
  min_support: number | null;
  context_chars: number;
  dropped_for_budget: number;
  sentences: number;
  supported_sentences: number;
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
  | "model_check" | "model_generation" | "http_client" | "internal"
  | "knowledge_lookup" | "retrieval" | "embedding" | "grounding";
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
  knowledge_revision?: number | null;
  grounding?: GroundingStatus | null;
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
  kind: "failure" | "recovered" | "bottleneck" | "cold_start" | "incomplete" | "not_an_execution"
    | "abstained" | "suppressed" | "invalid_citations";
  span_id: string | null;
  error_code: string | null;
  duration_ms: number | null;
  share: number | null;
  count: number | null;
  recent: boolean | null;
  reasons?: string[] | null;
}

export interface TraceKnowledge {
  base_id: string | null;
  revision: number | null;
  revision_id: string | null;
  revision_state: "published" | "unpublished" | null;
  strategy: KnowledgeStrategy | null;
  retrieval_mode: "dense" | "hybrid" | null;
  top_k: number | null;
  returned: number | null;
  chunk_ids: string[];
  similarities: number[];
  best_similarity: number | null;
  min_similarity: number | null;
  context_window: number | null;
  estimated_input_tokens: number | null;
  context_chars: number | null;
  dropped_for_budget: number | null;
  superseded: number | null;
  grounding: GroundingStatus | null;
  grounding_reasons: string[];
  sentences: number | null;
  supported_sentences: number | null;
  unsupported_figures: number | null;
  citations_total: number | null;
  citations_verified: number | null;
  citations_matched: number | null;
  citations_invalid: number | null;
  citations_unsupported: number | null;
  cited_chunk_ids: string[];
  embedding_model: string | null;
  embedding_input_tokens: number | null;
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
    retrieval_ms?: number | null;
    embedding_ms?: number | null;
    grounding_ms?: number | null;
  };
  history_messages: number | null;
  knowledge?: TraceKnowledge | null;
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
  model: string | null;
  finish_reason: string | null;
  usage: { input_tokens: number | null; output_tokens: number | null };
  latency_ms: number;
  trace_id: string;
  grounding?: GroundingSummary | null;
  knowledge?: PlaygroundKnowledge | null;
}
