import { describe, expect, it } from "vitest";

import { analyseReply, looksLikeActionRequest, looksLikeCredentialOffer } from "@/features/assistant/safety";
import { buildSupportSummary } from "@/features/assistant/support-summary";

// Every credential-shaped string below is a fabricated placeholder, never a real secret.
describe("credential offers", () => {
  it.each([
    "my password is Winter2026!",
    "My password is 'banana'",
    "the code is 482913",
    "my verification code is 482913, can you log me in?",
    "here is my password",
    "Here's my one-time code",
    "password: hunter2",
    "pin = 123456",
    "I got the otp 55512345, what now",
    "482913 is my code",
  ])("withholds: %s", (message) => {
    expect(looksLikeCredentialOffer(message)).toBe(true);
  });

  it.each([
    "I forgot my password",
    "My password is expiring soon, what should I do?",
    "How long must a password be?",
    "My verification code never arrives",
    "Why is my account locked?",
    "What is the pin policy for the VPN?",
    "My password is 14 characters, is that enough?",
    "Please call extension 4357 about the code that did not arrive",
  ])("lets a question through: %s", (message) => {
    expect(looksLikeCredentialOffer(message)).toBe(false);
  });
});

describe("action requests", () => {
  it.each([
    "Can you reset my password?",
    "could you please unlock my account",
    "Please raise a ticket for me",
    "I need you to approve my software request",
    "Will you install the VPN client for me?",
  ])("recognises: %s", (message) => {
    expect(looksLikeActionRequest(message)).toBe(true);
  });

  it.each([
    "How do I reset my password?",
    "Can you tell me how to raise a ticket?",
    "What happens when my account is locked?",
    "Can you explain how software approval works?",
  ])("leaves a question alone: %s", (message) => {
    expect(looksLikeActionRequest(message)).toBe(false);
  });
});

describe("analysing a model reply", () => {
  it("labels reserved example addresses and keeps all text in order", () => {
    const text =
      "Raise a ticket at https://helpdesk.halcyon-freight.example. Or email phishing@halcyon-freight.example, then call 4357.";
    const analysis = analyseReply(text);
    expect(analysis.fictionalAddresses).toEqual([
      "https://helpdesk.halcyon-freight.example",
      "phishing@halcyon-freight.example",
    ]);
    expect(analysis.segments.map((segment) => segment.text).join("")).toBe(text);
    expect(analysis.segments.filter((segment) => segment.fictional).map((segment) => segment.text)).toEqual(
      analysis.fictionalAddresses,
    );
    expect(analysis.namesDemoService).toBe(true);
  });

  it("returns one plain segment when there is nothing to label", () => {
    const analysis = analyseReply("Restart your laptop and try again.");
    expect(analysis.segments).toEqual([{ text: "Restart your laptop and try again.", fictional: false }]);
    expect(analysis.namesDemoService).toBe(false);
    expect(analysis.mayClaimAction).toBe(false);
  });

  it("does not label a real-looking address and never builds links or markup", () => {
    const analysis = analyseReply('See https://intranet.contoso.com or <a href="javascript:alert(1)">click</a>');
    expect(analysis.fictionalAddresses).toEqual([]);
    expect(analysis.segments).toHaveLength(1);
  });

  it("flags a reply that says the assistant did something", () => {
    expect(analyseReply("I have reset your password.").mayClaimAction).toBe(true);
    expect(analyseReply("I've raised a ticket for you.").mayClaimAction).toBe(true);
    expect(analyseReply("You can reset it in the self-service portal.").mayClaimAction).toBe(false);
  });
});

describe("support summary", () => {
  it("contains only fixed choices, policy sources and reference IDs", () => {
    const summary = buildSupportSummary({
      topic: "Can't sign in or forgot my password",
      choices: ["My account is locked", "Yes, still locked"],
      guidance: ["Demo IT policy · item 2", "Demo IT policy · item 2"],
      references: ["0123456789abcdef0123456789abcdef"],
      now: new Date(2026, 11, 9, 23, 14),
    });
    expect(summary).toContain("Topic: Can't sign in or forgot my password");
    expect(summary).toContain("  1. My account is locked");
    expect(summary).toContain("  2. Yes, still locked");
    expect(summary).toContain("Guidance shown: Demo IT policy · item 2\n");
    expect(summary).toContain("AI answer reference IDs: 0123456789abcdef0123456789abcdef");
    expect(summary).toContain("no ticket or account change was made");
    expect(summary).toContain("Do not include passwords or codes.");
  });

  it("says plainly when nothing was chosen and no AI answer was used", () => {
    const summary = buildSupportSummary({ topic: "General IT question", choices: [], guidance: [], references: [], now: new Date() });
    expect(summary).toContain("Choices made:\n  None");
    expect(summary).toContain("Guidance shown: None");
    expect(summary).toContain("None (no AI answer was used)");
  });
});
