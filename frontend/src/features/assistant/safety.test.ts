import { describe, expect, it } from "vitest";

import { looksLikeCredentialOffer } from "@/features/assistant/safety";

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
    "What is the hotel limit per night?",
    "My verification code never arrives",
    "Can I claim a 12 euro taxi ride?",
    "What is the pin policy for the corporate card?",
    "My password is 14 characters, is that enough?",
    "I submitted my claim 100 days after the trip",
  ])("lets a question through: %s", (message) => {
    expect(looksLikeCredentialOffer(message)).toBe(false);
  });
});
