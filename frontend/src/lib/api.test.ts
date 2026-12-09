import { describe, expect, it, vi } from "vitest";

import {
  AssistantApiError,
  MAX_HISTORY_ITEM_CHARS,
  MAX_HISTORY_ITEMS,
  buildHistory,
  sendAssistantMessage,
  type ChatTurn,
} from "@/lib/api";

describe("buildHistory", () => {
  it("keeps only the most recent turns and truncates long items", () => {
    const turns: ChatTurn[] = Array.from({ length: 13 }, (_, index) => ({
      role: index % 2 === 0 ? "user" : "assistant",
      content: index === 12 ? "x".repeat(MAX_HISTORY_ITEM_CHARS + 50) : `turn ${index}`,
    }));

    const history = buildHistory(turns);

    expect(history).toHaveLength(MAX_HISTORY_ITEMS);
    expect(history[0]?.content).toBe("turn 3");
    expect(history.at(-1)?.content).toHaveLength(MAX_HISTORY_ITEM_CHARS);
  });

  it("counts multibyte history as Unicode characters without splitting a surrogate pair", () => {
    const text = "界".repeat(MAX_HISTORY_ITEM_CHARS - 1) + "🔧🔧";
    expect(buildHistory([{ role: "assistant", content: text }])[0]?.content)
      .toBe("界".repeat(MAX_HISTORY_ITEM_CHARS - 1) + "🔧");
  });
});

describe("sendAssistantMessage", () => {
  it("rejects a success response that does not match the contract", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ reply: 42 }))),
    );

    await expect(sendAssistantMessage("hello", [])).rejects.toMatchObject({
      code: "invalid_response",
    });
  });

  it("reports a network failure without a reference ID", async () => {
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(new TypeError("offline")));

    const error: unknown = await sendAssistantMessage("hello", []).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(AssistantApiError);
    expect(error).toMatchObject({ code: "network_error", traceId: null });
  });

  it("falls back to the HTTP status when the error body is not the envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(new Response("Bad Gateway", { status: 502 })),
    );

    await expect(sendAssistantMessage("hello", [])).rejects.toMatchObject({
      code: "http_error",
      message: "The request failed (HTTP 502).",
    });
  });
});
