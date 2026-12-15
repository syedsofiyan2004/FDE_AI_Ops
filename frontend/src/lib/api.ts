export const MAX_MESSAGE_CHARS = 2000;
export const MAX_HISTORY_ITEMS = 10;
export const MAX_HISTORY_ITEM_CHARS = 4000;

const ASSISTANT_MESSAGES_URL = "/api/v1/assistant/messages";

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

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
  status: "verified" | "partially_verified" | "unverified" | "abstained" | "suppressed";
  knowledge_revision: number;
  sources: SourceReference[];
  related_sections: SourceReference[];
  unverified_labels: string[];
}

export interface AssistantReply {
  reply: string;
  prompt: { key: string; version: number };
  /** Null when no model was called, for example when the documents do not cover the question. */
  model: string | null;
  finish_reason: string | null;
  usage: { input_tokens: number | null; output_tokens: number | null };
  latency_ms: number;
  trace_id: string;
  grounding?: GroundingSummary | null;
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

const GROUNDING_STATUSES = ["verified", "partially_verified", "unverified", "abstained", "suppressed"];

function isSource(value: unknown): boolean {
  return isRecord(value) && typeof value.label === "string" && typeof value.number === "number"
    && typeof value.document_title === "string" && typeof value.section === "string" && typeof value.excerpt === "string";
}

function isGrounding(value: unknown): boolean {
  if (value === undefined || value === null) return true;
  return isRecord(value) && typeof value.status === "string" && GROUNDING_STATUSES.includes(value.status)
    && Array.isArray(value.sources) && value.sources.every(isSource)
    && Array.isArray(value.related_sections) && value.related_sections.every(isSource);
}

export function isAssistantReply(value: unknown): value is AssistantReply {
  if (!isRecord(value) || !isRecord(value.prompt) || !isRecord(value.usage)) {
    return false;
  }
  return (
    typeof value.reply === "string" &&
    typeof value.prompt.key === "string" &&
    typeof value.prompt.version === "number" &&
    (value.model === null || typeof value.model === "string") &&
    isGrounding(value.grounding) &&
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
