export const MAX_MESSAGE_CHARS = 2000;
export const MAX_HISTORY_ITEMS = 10;
export const MAX_HISTORY_ITEM_CHARS = 4000;

const ASSISTANT_MESSAGES_URL = "/api/v1/assistant/messages";

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AssistantReply {
  reply: string;
  prompt: { key: string; version: number };
  model: string;
  finish_reason: string | null;
  usage: { input_tokens: number | null; output_tokens: number | null };
  latency_ms: number;
  trace_id: string;
}

export class AssistantApiError extends Error {
  readonly code: string;
  readonly traceId: string | null;

  constructor(code: string, message: string, traceId: string | null) {
    super(message);
    this.name = "AssistantApiError";
    this.code = code;
    this.traceId = traceId;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNullableNumber(value: unknown): value is number | null {
  return value === null || typeof value === "number";
}

export function isAssistantReply(value: unknown): value is AssistantReply {
  if (!isRecord(value) || !isRecord(value.prompt) || !isRecord(value.usage)) {
    return false;
  }
  return (
    typeof value.reply === "string" &&
    typeof value.prompt.key === "string" &&
    typeof value.prompt.version === "number" &&
    typeof value.model === "string" &&
    (value.finish_reason === null || typeof value.finish_reason === "string") &&
    isNullableNumber(value.usage.input_tokens) &&
    isNullableNumber(value.usage.output_tokens) &&
    typeof value.latency_ms === "number" &&
    typeof value.trace_id === "string"
  );
}

function parseErrorEnvelope(value: unknown): { code: string; message: string; traceId: string | null } | null {
  if (!isRecord(value) || !isRecord(value.error)) {
    return null;
  }
  const { code, message, trace_id: traceId } = value.error;
  if (typeof code !== "string" || typeof message !== "string") {
    return null;
  }
  return { code, message, traceId: typeof traceId === "string" ? traceId : null };
}

export function buildHistory(turns: readonly ChatTurn[]): ChatTurn[] {
  return turns.slice(-MAX_HISTORY_ITEMS).map((turn) => ({
    role: turn.role,
    content: capCharacters(turn.content, MAX_HISTORY_ITEM_CHARS),
  }));
}

export function capCharacters(text: string, limit: number): string {
  // Measure Unicode code points like the API, and do not send lone UTF-16 surrogates.
  return Array.from(text.replace(/[\uD800-\uDFFF]/gu, "\uFFFD")).slice(0, limit).join("");
}

export async function sendAssistantMessage(
  message: string,
  previousTurns: readonly ChatTurn[],
): Promise<AssistantReply> {
  let response: Response;
  try {
    response = await fetch(ASSISTANT_MESSAGES_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: buildHistory(previousTurns) }),
    });
  } catch {
    throw new AssistantApiError(
      "network_error",
      "The assistant could not be reached. Check your connection and try again.",
      null,
    );
  }

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const envelope = parseErrorEnvelope(body);
    throw new AssistantApiError(
      envelope?.code ?? "http_error",
      envelope?.message ?? `The request failed (HTTP ${response.status}).`,
      envelope?.traceId ?? null,
    );
  }
  if (!isAssistantReply(body)) {
    throw new AssistantApiError(
      "invalid_response",
      "The assistant returned an unexpected response.",
      null,
    );
  }
  return body;
}
