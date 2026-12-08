"""Attribute names used on AI execution spans.

`gen_ai.*`, `server.*` and `error.type` follow the OpenTelemetry semantic conventions shipped with
opentelemetry-semantic-conventions 0.67b1 (GenAI conventions are still incubating upstream).
`aiops.*` and `ollama.*` are this application's own namespaces.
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
GEN_AI_SYSTEM_INSTRUCTIONS = "gen_ai.system_instructions"
GEN_AI_INPUT_MESSAGES = "gen_ai.input.messages"
GEN_AI_OUTPUT_MESSAGES = "gen_ai.output.messages"
SERVER_ADDRESS = "server.address"
SERVER_PORT = "server.port"
ERROR_TYPE = "error.type"

AIOPS_CHANNEL = "aiops.channel"
AIOPS_PROMPT_KEY = "aiops.prompt.key"
AIOPS_PROMPT_VERSION = "aiops.prompt.version"
AIOPS_PROMPT_VERSION_ID = "aiops.prompt.version_id"
AIOPS_HISTORY_MESSAGES = "aiops.request.history_messages"

OPERATION_CHAT = "chat"
