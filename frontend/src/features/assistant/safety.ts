/**
 * Client-side safeguards for the employee page. These are best-effort conveniences that run before a message
 * leaves the browser or after a reply arrives. They are not a security boundary: the API still applies its own
 * limits, and the engine's code-owned guidance still tells the model never to ask for credentials.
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

const ACTION_VERBS = "(?:reset|unlock|raise|create|open|submit|log|grant|approve|install|disable|enable|change|delete)";

const ACTION_REQUEST_PATTERNS: readonly RegExp[] = [
  new RegExp(`\\b(?:can|could|will|would)\\s+you\\s+(?:please\\s+)?${ACTION_VERBS}\\b`, "i"),
  new RegExp(`\\b${ACTION_VERBS}\\b[^.?!\\n]{0,40}\\bfor me\\b`, "i"),
  /\bi\s+(?:need|want)\s+you\s+to\b/i,
];

/** True when the employee asks the assistant itself to do something. ResolveIT can only give guidance. */
export function looksLikeActionRequest(message: string): boolean {
  return ACTION_REQUEST_PATTERNS.some((pattern) => pattern.test(message));
}

export interface ReplySegment {
  text: string;
  fictional: boolean;
}

/** Addresses on the reserved `.example` domain (RFC 2606): web addresses, hostnames and email addresses. */
const FICTIONAL_ADDRESS =
  /[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+example\b|(?:https?:\/\/)?(?:[A-Za-z0-9-]+\.)+example\b(?:\/[^\s)]*)?/gi;

const DEMO_SERVICE_NAMES = /\b(?:company portal|self-service portal|helpdesk|halcyon connect)\b/i;
const CLAIMED_ACTION =
  /\bi(?:'ve| have|'ll| will)?\s+(?:just\s+)?(?:reset|unlocked|raised|created|opened|submitted|logged|approved|installed|sent)\b/i;

export interface ReplyAnalysis {
  segments: readonly ReplySegment[];
  /** Distinct `.example` addresses found, in order of appearance. */
  fictionalAddresses: readonly string[];
  /** The reply names a service the synthetic policy invented (a portal, a helpdesk, a VPN client). */
  namesDemoService: boolean;
  /** The reply may say that the assistant did something. It did not. */
  mayClaimAction: boolean;
}

/**
 * Splits a model reply so reserved example addresses can be labelled. The text is never turned into a link or
 * markup: React renders every segment as plain text.
 */
export function analyseReply(text: string): ReplyAnalysis {
  const segments: ReplySegment[] = [];
  const addresses: string[] = [];
  let cursor = 0;
  for (const match of text.matchAll(FICTIONAL_ADDRESS)) {
    const address = match[0].replace(/[.,;:!?]+$/u, "");
    const start = match.index;
    if (start > cursor) {
      segments.push({ text: text.slice(cursor, start), fictional: false });
    }
    segments.push({ text: address, fictional: true });
    if (!addresses.includes(address)) {
      addresses.push(address);
    }
    cursor = start + address.length;
  }
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor), fictional: false });
  }
  return {
    segments,
    fictionalAddresses: addresses,
    namesDemoService: addresses.length > 0 || DEMO_SERVICE_NAMES.test(text),
    mayClaimAction: CLAIMED_ACTION.test(text),
  };
}
