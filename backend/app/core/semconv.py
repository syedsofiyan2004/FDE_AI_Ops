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
EXECUTE_SPAN = "ai_engine.execute"
RESOLVE_ACTIVE_PROMPT_SPAN = "prompt.resolve_active"
RESOLVE_SELECTED_PROMPT_SPAN = "prompt.resolve_version"
