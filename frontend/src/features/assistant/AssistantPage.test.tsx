import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, type Mock } from "vitest";

import { AssistantPage } from "@/features/assistant/AssistantPage";
import type { AssistantReply } from "@/lib/api";

const TRACE_ID = "0123456789abcdef0123456789abcdef";

function reply(text: string): AssistantReply {
  return {
    reply: text,
    prompt: { key: "employee-it-support", version: 1 },
    model: "qwen2.5:1.5b",
    finish_reason: "stop",
    usage: { input_tokens: 10, output_tokens: 5 },
    latency_ms: 1234,
    trace_id: TRACE_ID,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function mockFetch(...responses: Response[]): Mock<typeof fetch> {
  const fetchMock = vi.fn<typeof fetch>();
  for (const response of responses) {
    fetchMock.mockResolvedValueOnce(response);
  }
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function sentBody(fetchMock: Mock<typeof fetch>, call: number): unknown {
  const body = fetchMock.mock.calls[call]?.[1]?.body;
  if (typeof body !== "string") {
    throw new Error("expected a JSON string request body");
  }
  return JSON.parse(body);
}

async function ask(question: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Your question"), question);
  await user.click(screen.getByRole("button", { name: "Send" }));
  return user;
}

describe("AssistantPage", () => {
  it("shows the AI notice and enables Send only for a non-blank question", async () => {
    render(<AssistantPage />);
    const user = userEvent.setup();

    expect(screen.getByText("Answers are AI-generated and may be inaccurate")).toBeInTheDocument();
    const send = screen.getByRole("button", { name: "Send" });
    expect(send).toBeDisabled();

    await user.type(screen.getByLabelText("Your question"), "   ");
    expect(send).toBeDisabled();

    await user.type(screen.getByLabelText("Your question"), "VPN?");
    expect(send).toBeEnabled();
  });

  it("sends the trimmed question and shows the reply with its metadata", async () => {
    const fetchMock = mockFetch(jsonResponse(reply("Use the self-service portal.")));
    render(<AssistantPage />);

    await ask("  How do I reset my password?  ");

    expect(await screen.findByText("Use the self-service portal.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/assistant/messages");
    expect(sentBody(fetchMock, 0)).toEqual({ message: "How do I reset my password?", history: [] });
    expect(screen.getByTestId("reply-prompt")).toHaveTextContent("employee-it-support v1");
    expect(screen.getByTestId("reply-model")).toHaveTextContent("qwen2.5:1.5b");
    expect(screen.getByTestId("reply-latency")).toHaveTextContent("1.2 s");
    expect(screen.getByTestId("reply-tokens")).toHaveTextContent("10 in / 5 out");
    expect(screen.getByTestId("reply-trace-id")).toHaveTextContent(TRACE_ID);
  });

  it("sends earlier turns as history with the next question", async () => {
    const fetchMock = mockFetch(jsonResponse(reply("First answer")), jsonResponse(reply("Second")));
    render(<AssistantPage />);

    await ask("First question");
    await screen.findByText("First answer");
    await ask("Second question");
    await screen.findByText("Second");

    expect(sentBody(fetchMock, 1)).toEqual({
      message: "Second question",
      history: [
        { role: "user", content: "First question" },
        { role: "assistant", content: "First answer" },
      ],
    });
  });

  it("shows the error and its reference ID, and puts the question back for a retry", async () => {
    mockFetch(
      jsonResponse(
        {
          error: {
            code: "ai_backend_unavailable",
            message: "The AI service is unavailable. Try again shortly.",
            trace_id: TRACE_ID,
          },
        },
        503,
      ),
    );
    render(<AssistantPage />);

    await ask("Is the VPN down?");

    expect(
      await screen.findByText("The AI service is unavailable. Try again shortly."),
    ).toBeInTheDocument();
    expect(screen.getByTestId("error-trace-id")).toHaveTextContent(TRACE_ID);
    expect(screen.getByLabelText("Your question")).toHaveValue("Is the VPN down?");
    expect(screen.queryByText("You asked:")).not.toBeInTheDocument();
  });

  it("renders model output as plain text", async () => {
    mockFetch(jsonResponse(reply('<img src="x" alt="injected"> <b>bold</b>')));
    const { container } = render(<AssistantPage />);

    await ask("Show me markup");

    expect(await screen.findByText('<img src="x" alt="injected"> <b>bold</b>')).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
  });

  it("clears the conversation when New conversation is pressed", async () => {
    mockFetch(jsonResponse(reply("An answer")));
    render(<AssistantPage />);

    const user = await ask("A question");
    await screen.findByText("An answer");
    await user.click(screen.getByRole("button", { name: "New conversation" }));

    expect(screen.queryByText("An answer")).not.toBeInTheDocument();
    expect(screen.queryByText("A question")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New conversation" })).toBeDisabled();
  });
});
