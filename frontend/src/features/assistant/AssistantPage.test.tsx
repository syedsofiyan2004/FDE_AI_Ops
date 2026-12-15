import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi, type Mock } from "vitest";

import { AssistantPage } from "@/features/assistant/AssistantPage";
import { SUGGESTED_QUESTIONS } from "@/features/assistant/suggestions";
import type { AssistantReply } from "@/lib/api";

const TRACE_ID = "0123456789abcdef0123456789abcdef";

function reply(text: string, finish: string | null = "stop"): AssistantReply {
  return {
    reply: text, prompt: { key: "business-policy-assistant", version: 1 }, model: "qwen2.5:1.5b", finish_reason: finish,
    usage: { input_tokens: 10, output_tokens: 5 }, latency_ms: 1234, trace_id: TRACE_ID,
  };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function stubFetch(...responses: (Response | Error)[]): Mock<typeof fetch> {
  const mock = vi.fn<typeof fetch>();
  for (const response of responses) {
    if (response instanceof Error) mock.mockRejectedValueOnce(response);
    else mock.mockResolvedValueOnce(response);
  }
  vi.stubGlobal("fetch", mock);
  return mock;
}

function sentBody(fetchMock: Mock<typeof fetch>, call: number): unknown {
  const body = fetchMock.mock.calls[call]?.[1]?.body;
  if (typeof body !== "string") throw new Error("expected a JSON string request body");
  return JSON.parse(body);
}

async function ask(question: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Your question"), question);
  await user.click(screen.getByRole("button", { name: "Send" }));
  return user;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("reference application welcome", () => {
  it("is the Policy Assistant reference application with one Preview indicator and a link to the workspace", () => {
    render(<AssistantPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Policy Assistant" })).toBeVisible();
    expect(screen.getByText(/Reference Application/)).toBeVisible();
    expect(screen.getAllByText("Preview")).toHaveLength(1);
    expect(screen.getByRole("link", { name: /Admin workspace/ })).toHaveAttribute("href", "/admin");
    expect(document.title).toBe("Policy Assistant · Reference Application · AI Operations Hub");
  });

  it("has no IT guided help, fictional support channels or repeated synthetic-data banners", () => {
    render(<AssistantPage />);
    expect(screen.queryByRole("group", { name: "Common issues" })).not.toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/ResolveIT|service desk|extension|Synthetic demo|\.example/i);
  });

  it("fills the composer from a suggested question without sending it", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();
    const suggestions = within(screen.getByRole("group", { name: "Suggested questions" }));
    expect(suggestions.getAllByRole("button")).toHaveLength(SUGGESTED_QUESTIONS.length);

    await user.click(suggestions.getByRole("button", { name: SUGGESTED_QUESTIONS[0] }));

    expect(screen.getByLabelText("Your question")).toHaveValue(SUGGESTED_QUESTIONS[0]);
    expect(screen.getByLabelText("Your question")).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("enables Send only for a non-blank question", async () => {
    render(<AssistantPage />);
    const user = userEvent.setup();
    const send = screen.getByRole("button", { name: "Send" });
    expect(send).toBeDisabled();
    await user.type(screen.getByLabelText("Your question"), "   ");
    expect(send).toBeDisabled();
    await user.type(screen.getByLabelText("Your question"), "Hotel?");
    expect(send).toBeEnabled();
  });
});

describe("asking a question", () => {
  it("sends the trimmed question and shows the answer with its genuine reference and metadata", async () => {
    const fetchMock = stubFetch(json(reply("Up to 150 per night [TE-05].")));
    render(<AssistantPage />);

    const user = await ask("  What is the hotel limit?  ");

    expect(await screen.findByText("Up to 150 per night.")).toBeVisible();
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/assistant/messages");
    expect(sentBody(fetchMock, 0)).toEqual({ message: "What is the hotel limit?", history: [] });
    expect(screen.getByTestId("reply-trace-id")).not.toBeVisible();
    await user.click(screen.getByText("Technical details"));
    expect(screen.getByTestId("reply-prompt")).toHaveTextContent("business-policy-assistant v1");
    expect(screen.getByTestId("reply-model")).toHaveTextContent("qwen2.5:1.5b");
    expect(screen.getByTestId("reply-latency")).toHaveTextContent("1.2 s");
    expect(screen.getByTestId("reply-tokens")).toHaveTextContent("10 in / 5 out");
    expect(screen.getByTestId("reply-trace-id")).toBeVisible();
    expect(screen.getByTestId("reply-trace-id")).toHaveTextContent(TRACE_ID);
    expect(screen.getByRole("link", { name: /Investigate in Observability/ })).toHaveAttribute("href", `/admin/traces/${TRACE_ID}`);
    expect(screen.queryByRole("group", { name: "Suggested questions" })).not.toBeInTheDocument();
  });

  it("hides policy codes and bold markers in the displayed answer but sends earlier turns unchanged", async () => {
    const firstAnswer = "Up to **70 EUR** on a full travel day **[TE-06]**.";
    const fetchMock = stubFetch(json(reply(firstAnswer)), json(reply("Second")));
    render(<AssistantPage />);
    await ask("**Meal allowance?**");
    expect(await screen.findByText("Up to 70 EUR on a full travel day.")).toBeVisible();
    expect(screen.getByText("**Meal allowance?**")).toBeVisible();
    await ask("Second question");
    await screen.findByText("Second");
    expect(sentBody(fetchMock, 1)).toEqual({
      message: "Second question",
      history: [{ role: "user", content: "**Meal allowance?**" }, { role: "assistant", content: firstAnswer }],
    });
  });

  it("renders model output as plain text", async () => {
    stubFetch(json(reply('<img src="x" alt="injected"> <b>bold</b>')));
    const { container } = render(<AssistantPage />);
    await ask("Show me markup");
    expect(await screen.findByText('<img src="x" alt="injected"> <b>bold</b>')).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
  });

  it("copies the reference ID and keeps technical details folded away", async () => {
    stubFetch(json(reply("An answer.")));
    render(<AssistantPage />);
    const user = await ask("Question");
    await screen.findByText("An answer.");
    const details = screen.getByTestId("reply-model").closest("details");
    expect(details).not.toHaveAttribute("open");
    await user.click(screen.getByText("Technical details"));
    await user.click(screen.getByRole("button", { name: "Copy reference ID" }));
    expect(await navigator.clipboard.readText()).toBe(TRACE_ID);
  });

  it("shows verified sources with readable numbers and drops unverified labels", async () => {
    const source = {
      label: "S2", number: 2, document_title: "Travel and Expense Policy", document_version: 2,
      section: "Travel and Expense Policy > TE-06 Meals", effective_from: "2027-01-01",
      excerpt: "Meals: actual cost up to 70 for a full travel day.",
    };
    stubFetch(json({
      ...reply("You can claim up to 70 EUR for a full travel day [S2]. See also [S7]."),
      grounding: { status: "verified", knowledge_revision: 3, sources: [source], related_sections: [], unverified_labels: ["S7"] },
    }));
    render(<AssistantPage />);
    const user = await ask("Full-day meal allowance?");
    expect(await screen.findByText("You can claim up to 70 EUR for a full travel day [2]. See also.")).toBeVisible();
    const sources = within(screen.getByTestId("reply-sources"));
    expect(sources.getByText("Travel and Expense Policy")).toBeVisible();
    expect(sources.getByText(/TE-06 Meals · version 2, effective 2027-01-01/)).toBeVisible();
    await user.click(screen.getByText("Technical details"));
    expect(screen.getByTestId("reply-knowledge")).toHaveTextContent("Revision 3");
    expect(screen.getByTestId("reply-grounding")).toHaveTextContent("Each statement matches a listed source");
  });

  it("shows an abstention without claiming a model answered", async () => {
    stubFetch(json({
      ...reply("The published policy documents don't cover this question, so I can't answer it."),
      model: null, finish_reason: null, usage: { input_tokens: null, output_tokens: null },
      grounding: { status: "abstained", knowledge_revision: 3, sources: [], related_sections: [], unverified_labels: [] },
    }));
    render(<AssistantPage />);
    const user = await ask("How many days of parental leave?");
    expect(await screen.findByText("No answer in the published documents")).toBeVisible();
    await user.click(screen.getByText("Technical details"));
    expect(screen.getByTestId("reply-model")).toHaveTextContent("Not called");
  });

  it("warns when the answer stopped at the output limit", async () => {
    stubFetch(json(reply("Half an ans", "length")));
    render(<AssistantPage />);
    await ask("Question");
    expect(await screen.findByText("This answer may be cut short")).toBeVisible();
  });

  it("withholds a message that looks like it contains a password, without any request", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    await ask("my password is Winter2026!");
    expect(screen.getByText(/Message not sent/)).toBeVisible();
    expect(screen.queryByText("my password is Winter2026!")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("submits once while a request is running", async () => {
    let finish: (response: Response) => void = () => undefined;
    const fetchMock = vi.fn<typeof fetch>(() => new Promise<Response>((resolve) => { finish = resolve; }));
    vi.stubGlobal("fetch", fetchMock);
    render(<AssistantPage />);
    const user = userEvent.setup();
    const box = screen.getByLabelText("Your question");
    await user.type(box, "Question");
    await user.keyboard("{Enter}");
    await user.keyboard("{Enter}");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("Generating an answer");
    expect(box).toHaveAttribute("readonly");
    finish(json(reply("Done.")));
    expect(await screen.findByText("Done.")).toBeVisible();
    expect(box).not.toHaveAttribute("readonly");
  });

  it("clears the conversation when New conversation is pressed", async () => {
    const fetchMock = stubFetch(json(reply("An answer")), json(reply("A fresh answer")));
    render(<AssistantPage />);
    const user = await ask("A question");
    await screen.findByText("An answer");
    await user.click(screen.getByRole("button", { name: "New conversation" }));
    expect(screen.queryByText("An answer")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New conversation" })).toBeDisabled();
    await ask("A question");
    expect(await screen.findByText("A fresh answer")).toBeVisible();
    expect(sentBody(fetchMock, 1)).toEqual({ message: "A question", history: [] });
  });
});

describe("failures", () => {
  it("keeps the question and lets users reveal a failed execution's support reference", async () => {
    stubFetch(json({ error: { code: "ai_backend_timeout", message: "The AI service took too long. Try again.", trace_id: TRACE_ID } }, 504));
    render(<AssistantPage />);
    const user = await ask("Question");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText("The AI service took too long. Try again.")).toBeVisible();
    expect(within(alert).getByTestId("error-trace-id")).not.toBeVisible();
    await user.click(within(alert).getByText("Technical details"));
    expect(within(alert).getByTestId("error-trace-id")).toBeVisible();
    expect(within(alert).getByTestId("error-trace-id")).toHaveTextContent(TRACE_ID);
    expect(within(alert).getByRole("link", { name: /Investigate in Observability/ })).toHaveAttribute("href", `/admin/traces/${TRACE_ID}`);
    expect(screen.getByLabelText("Your question")).toHaveValue("Question");
  });

  it("says plainly when an error carries no reference ID", async () => {
    stubFetch(new TypeError("offline"));
    render(<AssistantPage />);
    await ask("Question");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText(/No reference ID is available for this error/)).toBeVisible();
    expect(within(alert).queryByRole("button", { name: "Copy reference ID" })).not.toBeInTheDocument();
  });
});
