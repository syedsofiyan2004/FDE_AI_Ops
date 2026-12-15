"""Span attribute names used across the application.

`gen_ai.*`, `server.*` and `error.type` follow the OpenTelemetry semantic conventions shipped with
opentelemetry-semantic-conventions 0.67b1 (GenAI conventions are still incubating upstream).
`aiops.*` and `ollama.*` are this application's own namespaces.

The GenAI content attributes (`gen_ai.system_instructions`, `gen_ai.input.messages`,
`gen_ai.output.messages`) are deliberately absent: message content is never recorded (ADR-007).
"""

GEN_AI_OPERATION_NAME = "gen_ai.operation.name"
GEN_AI_PROVIDER_NAME = "gen_ai.provider.name"
GEN_AI_REQUEST_MODEL = "gen_ai.request.model"
GEN_AI_REQUEST_TEMPERATURE = "gen_ai.request.temperature"
GEN_AI_REQUEST_MAX_TOKENS = "gen_ai.request.max_tokens"
GEN_AI_RESPONSE_MODEL = "gen_ai.response.model"
GEN_AI_RESPONSE_FINISH_REASONS = "gen_ai.response.finish_reasons"
GEN_AI_USAGE_INPUT_TOKENS = "gen_ai.usage.input_tokens"
GEN_AI_USAGE_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
SERVER_ADDRESS = "server.address"
SERVER_PORT = "server.port"
ERROR_TYPE = "error.type"

AIOPS_CHANNEL = "aiops.channel"
AIOPS_PROMPT_KEY = "aiops.prompt.key"
AIOPS_PROMPT_VERSION = "aiops.prompt.version"
AIOPS_PROMPT_VERSION_ID = "aiops.prompt.version_id"
AIOPS_HISTORY_MESSAGES = "aiops.request.history_messages"
AIOPS_CONFIG_VERSION = "aiops.config.version"
AIOPS_CONFIG_VERSION_ID = "aiops.config.version_id"
AIOPS_CONFIG_TIMEOUT_SECONDS = "aiops.config.timeout_seconds"
AIOPS_CONFIG_KEEP_ALIVE = "aiops.config.keep_alive"

OLLAMA_TOTAL_DURATION_MS = "ollama.total_duration_ms"
OLLAMA_LOAD_DURATION_MS = "ollama.load_duration_ms"
OLLAMA_PROMPT_EVAL_DURATION_MS = "ollama.prompt_eval_duration_ms"
OLLAMA_EVAL_DURATION_MS = "ollama.eval_duration_ms"
OLLAMA_TIMING_ATTRIBUTES = frozenset(
    {
        OLLAMA_TOTAL_DURATION_MS,
        OLLAMA_LOAD_DURATION_MS,
        OLLAMA_PROMPT_EVAL_DURATION_MS,
        OLLAMA_EVAL_DURATION_MS,
    }
)

BEDROCK_LATENCY_MS = "aws.bedrock.latency_ms"
PROVIDER_TIMING_ATTRIBUTES = {
    "ollama": OLLAMA_TIMING_ATTRIBUTES,
    "bedrock": frozenset({BEDROCK_LATENCY_MS}),
}

FINISH_REASONS = frozenset(
    {
        "stop",
        "length",
        "end_turn",
        "max_tokens",
        "stop_sequence",
        "guardrail_intervened",
        "content_filtered",
        "model_context_window_exceeded",
    }
)


def safe_finish_reason(value: object) -> str | None:
    return value if isinstance(value, str) and value in FINISH_REASONS else None


OPERATION_CHAT = "chat"
OPERATION_EMBEDDINGS = "embeddings"
EXECUTE_SPAN = "ai_engine.execute"
RESOLVE_ACTIVE_PROMPT_SPAN = "prompt.resolve_active"
RESOLVE_SELECTED_PROMPT_SPAN = "prompt.resolve_version"
KNOWLEDGE_RESOLVE_SPAN = "knowledge.resolve_revision"
KNOWLEDGE_RETRIEVE_SPAN = "knowledge.retrieve"
KNOWLEDGE_CONTEXT_SPAN = "knowledge.load_context"
GROUNDING_VERIFY_SPAN = "grounding.verify"
KNOWLEDGE_INGEST_SPAN = "knowledge.ingest"
PREVIEW_RETRIEVAL_SPAN = "ai_engine.preview_retrieval"

# Knowledge and retrieval metadata (ADR-037). Identifiers, numbers and enums only: titles,
# headings, keys, query text and passage text are never recorded.
AIOPS_KNOWLEDGE_BASE_ID = "aiops.knowledge.base_id"
AIOPS_KNOWLEDGE_REVISION = "aiops.knowledge.revision"
AIOPS_KNOWLEDGE_REVISION_ID = "aiops.knowledge.revision_id"
AIOPS_KNOWLEDGE_REVISION_STATE = "aiops.knowledge.revision_state"
AIOPS_KNOWLEDGE_STRATEGY = "aiops.knowledge.strategy"
AIOPS_KNOWLEDGE_PROFILE_ID = "aiops.knowledge.profile_id"
AIOPS_KNOWLEDGE_DOCUMENT_VERSION_ID = "aiops.knowledge.document_version_id"
AIOPS_KNOWLEDGE_CHUNKS = "aiops.knowledge.chunks"
AIOPS_RETRIEVAL_MODE = "aiops.retrieval.mode"
AIOPS_RETRIEVAL_TOP_K = "aiops.retrieval.top_k"
AIOPS_RETRIEVAL_CANDIDATES = "aiops.retrieval.candidates"
AIOPS_RETRIEVAL_DENSE_CANDIDATES = "aiops.retrieval.dense_candidates"
AIOPS_RETRIEVAL_LEXICAL_CANDIDATES = "aiops.retrieval.lexical_candidates"
AIOPS_RETRIEVAL_RETURNED = "aiops.retrieval.returned"
AIOPS_RETRIEVAL_CHUNK_IDS = "aiops.retrieval.chunk_ids"
AIOPS_RETRIEVAL_SIMILARITIES = "aiops.retrieval.similarities"
AIOPS_RETRIEVAL_BEST_SIMILARITY = "aiops.retrieval.best_similarity"
AIOPS_RETRIEVAL_MIN_SIMILARITY = "aiops.retrieval.min_similarity"
AIOPS_RETRIEVAL_CONTEXT_CHARS = "aiops.retrieval.context_chars"
AIOPS_RETRIEVAL_DROPPED_FOR_BUDGET = "aiops.retrieval.dropped_for_budget"
AIOPS_RETRIEVAL_SUPERSEDED = "aiops.retrieval.superseded"
AIOPS_RETRIEVAL_QUERY_TURNS = "aiops.retrieval.query_turns"
AIOPS_RETRIEVAL_OUTCOME = "aiops.retrieval.outcome"
AIOPS_CONTEXT_WINDOW = "aiops.context.window"
AIOPS_CONTEXT_ESTIMATED_TOKENS = "aiops.context.estimated_input_tokens"
AIOPS_EMBEDDING_DIMENSIONS = "aiops.embedding.dimensions"
AIOPS_EMBEDDING_INPUTS = "aiops.embedding.inputs"
AIOPS_EMBEDDING_PURPOSE = "aiops.embedding.purpose"
AIOPS_GROUNDING_STATUS = "aiops.grounding.status"
AIOPS_GROUNDING_REASONS = "aiops.grounding.reasons"
AIOPS_GROUNDING_SENTENCES = "aiops.grounding.sentences"
AIOPS_GROUNDING_SUPPORTED_SENTENCES = "aiops.grounding.supported_sentences"
AIOPS_GROUNDING_UNSUPPORTED_FIGURES = "aiops.grounding.unsupported_figures"
AIOPS_GROUNDING_MIN_SUPPORT = "aiops.grounding.min_support"
AIOPS_CITATIONS_TOTAL = "aiops.citations.total"
AIOPS_CITATIONS_VERIFIED = "aiops.citations.verified"
AIOPS_CITATIONS_MATCHED = "aiops.citations.matched"
AIOPS_CITATIONS_INVALID = "aiops.citations.invalid"
AIOPS_CITATIONS_UNSUPPORTED = "aiops.citations.unsupported"
AIOPS_CITATIONS_CHUNK_IDS = "aiops.citations.chunk_ids"

KNOWLEDGE_TEXT_ATTRIBUTES = frozenset(
    {
        AIOPS_RETRIEVAL_MODE,
        AIOPS_KNOWLEDGE_STRATEGY,
        AIOPS_KNOWLEDGE_REVISION_STATE,
        AIOPS_RETRIEVAL_OUTCOME,
        AIOPS_GROUNDING_STATUS,
        AIOPS_EMBEDDING_PURPOSE,
    }
)
