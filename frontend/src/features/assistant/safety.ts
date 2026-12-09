/**
 * Client-side safeguard for the reference application. It is a best-effort convenience that runs before a
 * message leaves the browser. It is not a security boundary: the API still applies its own limits, never records
 * message content, and the engine's code-owned guidance tells the model never to ask for credentials.
 */

const SECRET_WORDS =
  "(?:password|passcode|passphrase|pin|otp|one[- ]time (?:code|password|passcode)|(?:verification|security|login|sign[- ]?in|mfa|2fa|authenticator) code)";

const CREDENTIAL_OFFER_PATTERNS: readonly RegExp[] = [
  // "here's my password", "here is the code"
  new RegExp(`\\bhere(?:'s| is| are)\\s+(?:my|the)\\s+(?:\\w+\\s+)?${SECRET_WORDS}`, "i"),
  // A 6 to 8 digit number anywhere in a message that talks about a code or PIN.
  /\b(?:code|otp|pin|passcode)\b[^\n]{0,60}\b\d{6,8}\b|\b\d{6,8}\b[^\n]{0,60}\b(?:code|otp|pin|passcode)\b/i,
];

/** "my password is X", "code: X", "pin = X": what follows the secret word. */
const SECRET_THEN_VALUE = new RegExp(`\\b${SECRET_WORDS}\\s*(?:is|was|=|:)\\s*(\\S+)`, "gi");

/** A token that is quoted, or looks like a password or code rather than an ordinary word such as "expiring". */
function looksLikeSecretValue(token: string): boolean {
  if (/^["'“‘`]/u.test(token)) {
    return true;
  }
  const bare = token.replace(/[.,;)\]}"'”’`]+$/u, "");
  if (/^\d+$/u.test(bare)) {
    return bare.length >= 4;
  }
  const hasLetter = /\p{L}/u.test(bare);
  const hasDigit = /\d/u.test(bare);
  const hasSymbol = /[!@#$%^&*_+=]/u.test(bare);
  return (hasLetter && hasDigit) || (hasSymbol && bare.length >= 6);
}

/** True when the message looks like it contains, or is offering, a password or a one-time code. */
export function looksLikeCredentialOffer(message: string): boolean {
  if (CREDENTIAL_OFFER_PATTERNS.some((pattern) => pattern.test(message))) {
    return true;
  }
  return [...message.matchAll(SECRET_THEN_VALUE)].some((match) => looksLikeSecretValue(match[1] ?? ""));
}
