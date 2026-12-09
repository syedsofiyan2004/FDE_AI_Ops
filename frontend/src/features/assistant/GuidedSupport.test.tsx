import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi, type Mock } from "vitest";

import { AssistantPage } from "@/features/assistant/AssistantPage";
import type { AssistantReply } from "@/lib/api";

const TRACE_ID = "0123456789abcdef0123456789abcdef";

function reply(text: string): AssistantReply {
  return {
    reply: text, prompt: { key: "employee-it-support", version: 1 }, model: "qwen2.5:1.5b", finish_reason: "stop",
    usage: { input_tokens: 10, output_tokens: 5 }, latency_ms: 1234, trace_id: TRACE_ID,
  };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function stubFetch(...responses: Response[]): Mock<typeof fetch> {
  const mock = vi.fn<typeof fetch>();
  for (const response of responses) mock.mockResolvedValueOnce(response);
  vi.stubGlobal("fetch", mock);
  return mock;
}

function sentBody(mock: Mock<typeof fetch>, call: number): { message: string; history: { role: string; content: string }[] } {
  const body = mock.mock.calls[call]?.[1]?.body;
  if (typeof body !== "string") throw new Error("expected a JSON string request body");
  return JSON.parse(body) as { message: string; history: { role: string; content: string }[] };
}

async function pick(user: ReturnType<typeof userEvent.setup>, name: string | RegExp) {
  const options = within(screen.getByRole("group", { name: "Reply options" }));
  await user.click(options.getByRole("button", { name }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("a guided sign-in conversation", () => {
  it("asks clarifying questions, gives the policy answer and never calls the API", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Can't sign in or forgot my password/ }));
    expect(await screen.findByText(/Which of these best describes the problem/)).toBeVisible();
    expect(screen.getByText("Guided help · reviewed demo policy · no AI")).toBeVisible();

    await pick(user, "My account is locked");
    expect(await screen.findByText(/locked accounts unlock automatically after 15 minutes/)).toBeVisible();
    expect(screen.getByText("Is your account still locked after waiting?")).toBeVisible();
    // Earlier options are gone; only the latest question offers replies.
    expect(screen.getAllByRole("group", { name: "Reply options" })).toHaveLength(1);

    await pick(user, "Yes, still locked");
    expect(await screen.findByText("Is it urgent?")).toBeVisible();
    await pick(user, "Yes, it's urgent");

    expect(await screen.findByText(/call the service desk on extension 4357/)).toBeVisible();
    const fictional = screen.getByTestId("fictional-references");
    expect(within(fictional).getByText("Fictional in this demonstration")).toBeVisible();
    expect(within(fictional).getByText("Extension 4357")).toBeVisible();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("confirms resolution and offers another topic", async () => {
    stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Install or request software/ }));
    await pick(user, "Yes, I have approval");
    expect(await screen.findByText(/fulfilled within 2 business days/)).toBeVisible();
    await pick(user, "That fixed it");

    expect(await screen.findByText(/Glad that helped/)).toBeVisible();
    await pick(user, "Choose another topic");
    expect(await screen.findByText("Which of these do you need help with?")).toBeVisible();
  });

  it("hands over a copyable support summary when the issue is unresolved, and never pretends to raise a ticket", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Can't sign in or forgot my password/ }));
    await pick(user, "My account is locked");
    await pick(user, "Yes, still locked");
    await pick(user, "No, it can wait");

    expect(await screen.findByText(/I cannot raise a ticket or change your account from here/)).toBeVisible();
    const summary = screen.getByTestId("support-summary");
    expect(summary).toHaveTextContent("Topic: Can't sign in or forgot my password");
    expect(summary).toHaveTextContent("1. My account is locked");
    expect(summary).toHaveTextContent("2. Yes, still locked");
    expect(summary).toHaveTextContent("Guidance shown: Demo IT policy · items 1 and 2; Demo IT policy · item 2");
    expect(summary).toHaveTextContent("None (no AI answer was used)");
    expect(screen.getByText(/Nothing has been sent/)).toBeVisible();
    expect(screen.queryByText(/ticket (?:has been|was) (?:raised|created)/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Copy support summary" }));
    expect(await navigator.clipboard.readText()).toBe(summary.textContent);
    expect(await screen.findByText("Support summary copied.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("is honest when the policy has no guidance, and offers a summary instead of a fix", async () => {
    stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Can't sign in or forgot my password/ }));
    await pick(user, /not receiving a verification code/);

    expect(await screen.findByText(/does not cover codes that are missing or late/)).toBeVisible();
    expect(screen.getByText(/I will not guess at a fix/)).toBeVisible();
    expect(screen.getByTestId("support-summary")).toBeVisible();
  });

  it("labels fictional references and lists the policy source under About this guidance", async () => {
    stubFetch();
    const { container } = render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Can't sign in or forgot my password/ }));
    await pick(user, "I've forgotten my password");

    expect(await screen.findByText(/reset your password yourself with the self-service portal/)).toBeVisible();
    expect(screen.getByText("selfservice.halcyon-freight.example")).toBeVisible();
    expect(container.querySelector("main a")).toBeNull();
    const source = screen.getAllByTestId("guided-source").at(-1);
    expect(source).toHaveTextContent("Demo IT policy · item 1");
    expect(source?.closest("details")).not.toHaveAttribute("open");
  });

  it("moves keyboard focus to the first reply option of each new step", async () => {
    stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Connect to the VPN/ }));
    expect(await screen.findByRole("button", { name: "Not yet" })).toHaveFocus();
  });
});

describe("guided help and AI answers stay distinguishable", () => {
  it("shows the AI badge and a reference ID only on AI answers, and offers contextual quick replies", async () => {
    stubFetch(json(reply("Install the client and sign in.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "How do I connect to the VPN from home?");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const message = await screen.findByTestId("ai-message");
    expect(within(message).getByText("AI-generated answer · may be inaccurate")).toBeVisible();
    expect(within(message).getByTestId("reply-trace-id")).toHaveTextContent(TRACE_ID);
    expect(screen.queryByTestId("guided-message")).not.toBeInTheDocument();

    const options = within(screen.getByRole("group", { name: "Reply options" }));
    expect(options.getByRole("button", { name: "That solved it" })).toBeVisible();
    expect(options.getByRole("button", { name: "I still need help" })).toBeVisible();
    await user.click(options.getByRole("button", { name: "Guided help: Connect to the VPN" }));

    const guided = await screen.findByTestId("guided-message");
    expect(within(guided).getByText("Guided help · reviewed demo policy · no AI")).toBeVisible();
    expect(within(guided).queryByTestId("reply-trace-id")).not.toBeInTheDocument();
  });

  it("closes the conversation after an AI answer solved the problem, without another request", async () => {
    const fetchMock = stubFetch(json(reply("Try again later.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Question");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Try again later.");
    await pick(user, "That solved it");

    expect(await screen.findByText(/Glad that helped/)).toBeVisible();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("builds the summary after an unresolved AI answer from the genuine reference ID, not from what was typed", async () => {
    stubFetch(json(reply("Try restarting.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "My printer shows an odd error HIDDEN-MARKER");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Try restarting.");
    await pick(user, "I still need help");

    const summary = await screen.findByTestId("support-summary");
    expect(summary).toHaveTextContent(`AI answer reference IDs: ${TRACE_ID}`);
    expect(summary).toHaveTextContent("Topic: General IT question");
    expect(summary).not.toHaveTextContent("HIDDEN-MARKER");
  });

  it("sends the guided exchange as history when the employee then asks a question", async () => {
    const fetchMock = stubFetch(json(reply("Here is more.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /Can't sign in or forgot my password/ }));
    await pick(user, "My account is locked");
    await user.type(screen.getByLabelText("Your question"), "I waited and it is still locked");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Here is more.");

    const { history } = sentBody(fetchMock, 0);
    expect(history.map((turn) => turn.role)).toEqual(["user", "assistant", "user", "assistant"]);
    expect(history[0]?.content).toBe("Can't sign in or forgot my password");
    expect(history[3]?.content).toContain("locked accounts unlock automatically after 15 minutes");
  });
});

describe("credential offers and action requests", () => {
  it("withholds a message that contains a credential, keeps it out of the page and the request, and warns", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "my password is Winter2026!");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText(/Please do not share passwords, one-time codes or verification codes/)).toBeVisible();
    expect(screen.getByText("Message not sent. It looked like it contained a password or code.")).toBeVisible();
    expect(document.body).not.toHaveTextContent("Winter2026");
    expect(screen.getByLabelText("Your question")).toHaveValue("");
    expect(fetchMock).not.toHaveBeenCalled();

    await pick(user, "Show password reset steps");
    expect(await screen.findByText(/reset your password yourself with the self-service portal/)).toBeVisible();
  });

  it("explains that ResolveIT cannot act, instead of sending an action request to the model", async () => {
    const fetchMock = stubFetch();
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Can you reset my password?");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText(/cannot reset a password, unlock an account, raise a ticket or approve anything/)).toBeVisible();
    expect(screen.getByText(/has not done any of those things/)).toBeVisible();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("invalid and fictional links in AI answers", () => {
  it("labels reserved example addresses as fictional, never as links", async () => {
    stubFetch(json(reply(
      "Raise a ticket at https://helpdesk.halcyon-freight.example or see [help](javascript:alert(1)) and <a href=\"https://x.test\">here</a>.",
    )));
    const { container } = render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Something odd");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const message = await screen.findByTestId("ai-message");
    expect(within(message).getByText("https://helpdesk.halcyon-freight.example")).toBeVisible();
    expect(within(message).getByText("fictional")).toBeInTheDocument();
    expect(within(message).getByText("Demo references are fictional")).toBeVisible();
    expect(container.querySelector("a[href]:not([href='/admin'])")).toBeNull();
    expect(container.querySelector("mark")).not.toBeNull();
    expect(message).toHaveTextContent("[help](javascript:alert(1))");
    expect(message).toHaveTextContent('<a href="https://x.test">here</a>');
  });

  it("warns when an answer claims an action was taken", async () => {
    stubFetch(json(reply("I have reset your password.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Help");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Nothing was done for you")).toBeVisible();
  });
});

describe("composer", () => {
  it("sends on Enter and keeps Shift+Enter for a new line", async () => {
    const fetchMock = stubFetch(json(reply("Done.")));
    render(<AssistantPage />);
    const user = userEvent.setup();
    const box = screen.getByLabelText("Your question");

    await user.type(box, "line one{Shift>}{Enter}{/Shift}line two");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(box).toHaveValue("line one\nline two");

    await user.keyboard("{Enter}");
    expect(await screen.findByText("Done.")).toBeVisible();
    expect(sentBody(fetchMock, 0).message).toBe("line one\nline two");
  });

  it("shows a loading bubble while an answer is generated, and the same box keeps its focus", async () => {
    let finish: (response: Response) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn<typeof fetch>(() => new Promise<Response>((resolve) => { finish = resolve; })));
    render(<AssistantPage />);
    const user = userEvent.setup();
    const box = screen.getByLabelText("Your question");

    await user.type(box, "Question{Enter}");
    expect(screen.getByRole("status")).toHaveTextContent("Generating an answer");
    expect(screen.queryByTestId("guided-message")).not.toBeInTheDocument();
    expect(box).toBeInTheDocument();
    expect(box).toHaveFocus();

    finish(json(reply("Finished.")));
    expect(await screen.findByText("Finished.")).toBeVisible();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("offers a way back to every topic after an answer", async () => {
    stubFetch(json(reply("Answer.")));
    render(<AssistantPage />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Your question"), "Question{Enter}");
    await screen.findByText("Answer.");
    await user.click(screen.getByRole("button", { name: "Browse all topics" }));

    expect(await screen.findByText("Which of these do you need help with?")).toBeVisible();
  });
});
