import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi, type Mock } from "vitest";

import { AssistantPage } from "@/features/assistant/AssistantPage";
import type { AssistantReply } from "@/lib/api";

const TRACE_ID = "0123456789abcdef0123456789abcdef";

function reply(text: string, finish: string | null = "stop"): AssistantReply {
  return {
    reply: text, prompt: { key: "employee-it-support", version: 1 }, model: "qwen2.5:1.5b", finish_reason: finish,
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

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("welcome and common issues", () => {
  it("offers six common issues, and choosing one starts guided help without sending anything", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    const issues = within(screen.getByRole("group", { name: "Common issues" }));
    expect(issues.getAllByRole("button")).toHaveLength(6);
    await user.click(issues.getByRole("button", { name: /Connect to the VPN/ }));

    expect(await screen.findByText("Have you already installed the VPN client, Halcyon Connect?")).toBeVisible();
    expect(screen.getByLabelText("Your question")).toHaveValue("");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("hides the common issues once a conversation has begun", async () => {
    stubFetch(json(reply("Use the self-service portal.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Where do I start?");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Use the self-service portal.")).toBeVisible();
    expect(screen.queryByRole("group", { name: "Common issues" })).not.toBeInTheDocument();
  });

  it("is honest that the assistant only gives guidance, and keeps the demo status and credential warning visible", () => {
    render(<AssistantPage />);
    expect(screen.getByText(/cannot reset a password, raise a ticket or change anything for you/)).toBeVisible();
    expect(screen.getByText("Synthetic demo")).toBeVisible();
    expect(screen.getByText(/Never type passwords or one-time codes/)).toBeVisible();
  });

  it("is branded ResolveIT Assistant and links to the ResolveIT Admin Centre", () => {
    render(<AssistantPage />);
    expect(screen.getByRole("heading", { level: 1, name: "ResolveIT Assistant" })).toBeVisible();
    expect(screen.getByRole("link", { name: /Admin Centre/ })).toHaveAttribute("href", "/admin");
    expect(document.title).toBe("ResolveIT Assistant");
  });
});

describe("reference ID and technical details", () => {
  it("shows the reference ID beside a copy button and announces the copy", async () => {
    stubFetch(json(reply("An answer.")));
    render(<AssistantPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("An answer.")).toBeVisible();

    expect(screen.getByTestId("reply-trace-id")).toHaveTextContent(TRACE_ID);
    await user.click(screen.getByRole("button", { name: "Copy reference ID" }));

    expect(await navigator.clipboard.readText()).toBe(TRACE_ID);
    expect(await screen.findByText("Reference ID copied.")).toBeInTheDocument();
  });

  it("keeps prompt, model, latency and token details folded away by default", async () => {
    stubFetch(json(reply("An answer.")));
    render(<AssistantPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("An answer.");

    const details = screen.getByTestId("reply-model").closest("details");
    expect(details).not.toBeNull();
    expect(details).not.toHaveAttribute("open");
    expect(within(details as HTMLElement).getByText("Technical details")).toBeVisible();
  });

  it("offers a copy button for a failed request's reference ID", async () => {
    stubFetch(json({ error: { code: "ai_backend_timeout", message: "The AI service took too long. Try again.", trace_id: TRACE_ID } }, 504));
    render(<AssistantPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const alert = await screen.findByRole("alert");
    expect(within(alert).getByTestId("error-trace-id")).toHaveTextContent(TRACE_ID);
    await user.click(within(alert).getByRole("button", { name: "Copy reference ID" }));
    expect(await navigator.clipboard.readText()).toBe(TRACE_ID);
    expect(screen.getByLabelText("Your question")).toHaveValue("Question");
  });

  it("says plainly when an error carries no reference ID", async () => {
    stubFetch(new TypeError("offline"));
    render(<AssistantPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText(/No reference ID is available for this error/)).toBeVisible();
    expect(within(alert).queryByRole("button", { name: "Copy reference ID" })).not.toBeInTheDocument();
  });

  it("warns when the model stopped at its length limit", async () => {
    stubFetch(json(reply("Half an ans", "length")));
    render(<AssistantPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("This answer may be cut short")).toBeVisible();
  });
});

describe("sending", () => {
  it("submits once while a request is running and keeps focus in the question box", async () => {
    let finish: (response: Response) => void = () => undefined;
    const fetchMock = vi.fn<typeof fetch>(() => new Promise<Response>((resolve) => { finish = resolve; }));
    vi.stubGlobal("fetch", fetchMock);
    render(<AssistantPage />);
    const user = userEvent.setup();
    const box = screen.getByLabelText("Your question");

    await user.type(box, "Question");
    await user.keyboard("{Control>}{Enter}{/Control}");
    await user.keyboard("{Control>}{Enter}{/Control}");

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("Generating an answer");
    expect(box).toHaveAttribute("readonly");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();

    finish(json(reply("Done.")));
    expect(await screen.findByText("Done.")).toBeVisible();
    expect(box).not.toHaveAttribute("readonly");
  });
});
