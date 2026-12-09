/**
 * Deterministic guided support (ADR-028).
 *
 * Every word here is reviewed, fixed content that restates items 1 to 7 of the synthetic Halcyon Freight
 * IT support policy (see `backend/app/modules/prompts/seed_data.py`; `guided-support.test.ts` fails if the two
 * drift apart). Nothing is generated, no model is called and no request is sent. Where the policy is silent the
 * node says so and hands over a copyable summary instead of guessing.
 *
 * The policy names services that do not exist in this demonstration (a Company Portal app, a self-service portal,
 * a helpdesk address, phone extensions). Each node that mentions one lists it under `fictional` so the page can
 * label it. No node may claim that ResolveIT performed an action.
 */

export type ScenarioId = "signin" | "vpn" | "software" | "laptop" | "phishing" | "hours";

export interface FictionalReference {
  name: string;
  note: string;
}

export interface GuidedOption {
  label: string;
  next: string;
}

export interface GuidedNode {
  id: string;
  scenario: ScenarioId | null;
  /** Options render as full-width rows (a choice between topics or situations) or compact pills (yes or no). */
  layout: "list" | "pills";
  paragraphs: readonly string[];
  steps?: readonly string[];
  caution?: string;
  /** The reviewed policy item this content restates. */
  source: string;
  fictional?: readonly FictionalReference[];
  options: readonly GuidedOption[];
  /** A handoff shows the policy's contact route and a copyable support summary. */
  handoff?: boolean;
}

export interface Scenario {
  id: ScenarioId;
  title: string;
  blurb: string;
  /** The first node of the scenario. */
  start: string;
  /** Words that suggest this scenario when an employee types a question. Used only to offer guided help. */
  hints: RegExp;
}

const SELF_SERVICE: FictionalReference = {
  name: "selfservice.halcyon-freight.example",
  note: "A reserved .example address named by the demo policy. No self-service portal exists here.",
};
const HELPDESK: FictionalReference = {
  name: "helpdesk.halcyon-freight.example",
  note: "A reserved .example address named by the demo policy. No ticket system exists here.",
};
const PHISHING_MAILBOX: FictionalReference = {
  name: "phishing@halcyon-freight.example",
  note: "A reserved .example mailbox named by the demo policy. Nothing receives mail there.",
};
const COMPANY_PORTAL: FictionalReference = {
  name: "Company Portal app",
  note: "Named by the demo policy. It is not part of this demonstration and cannot be opened from here.",
};
const HALCYON_CONNECT: FictionalReference = {
  name: "Halcyon Connect",
  note: "The VPN client named by the demo policy. It is fictional; nothing can be installed from here.",
};
const DESK_EXTENSION: FictionalReference = {
  name: "Extension 4357",
  note: "A synthetic service desk number from the demo policy, not a real phone line.",
};
const ONCALL_EXTENSION: FictionalReference = {
  name: "Extension 4300",
  note: "A synthetic on-call number from the demo policy, not a real phone line.",
};

const POLICY = "Demo IT policy";
const RESOLUTION: readonly GuidedOption[] = [
  { label: "That fixed it", next: "general.resolved" },
  { label: "I still need help", next: "general.unresolved" },
];
const GAP_NOTE =
  "The demo policy does not cover this, so I will not guess at a fix. The safest next step is to contact IT yourself.";

function nodes(...list: GuidedNode[]): Record<string, GuidedNode> {
  return Object.fromEntries(list.map((node) => [node.id, node]));
}

export const GUIDED_NODES: Readonly<Record<string, GuidedNode>> = nodes(
  {
    id: "general.topics",
    scenario: null,
    layout: "list",
    paragraphs: ["Which of these do you need help with?"],
    source: "ResolveIT guided topics",
    options: [
      { label: "I can't sign in or I forgot my password", next: "signin.start" },
      { label: "Connect to the VPN", next: "vpn.start" },
      { label: "Install or request software", next: "software.start" },
      { label: "My laptop is faulty or needs replacing", next: "laptop.start" },
      { label: "I received a suspicious email", next: "phishing.start" },
      { label: "Service desk hours and urgent help", next: "hours.start" },
    ],
  },
  {
    id: "general.resolved",
    scenario: null,
    layout: "list",
    paragraphs: [
      "Glad that helped. Nothing was recorded or sent, because this demonstration does not keep conversations.",
      "If something else comes up, choose a topic or type your question.",
    ],
    source: "ResolveIT guided help",
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },
  {
    id: "general.unresolved",
    scenario: null,
    layout: "list",
    handoff: true,
    paragraphs: [
      "I am sorry that did not solve it. I cannot raise a ticket or change your account from here, so the next step is to contact IT yourself.",
      "From the demo policy: the service desk is on extension 4357, open 08:00 to 18:00 UK time, Monday to Friday. Outside those hours the on-call line, extension 4300, is for business-critical outages only. The policy also names a helpdesk address for raising a ticket.",
      "Copy the summary below and give it to IT so you do not have to explain it again.",
    ],
    source: `${POLICY} · item 7 and the fallback instruction`,
    fictional: [DESK_EXTENSION, ONCALL_EXTENSION, HELPDESK],
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },
  {
    id: "general.action-request",
    scenario: null,
    layout: "list",
    paragraphs: [
      "ResolveIT gives guidance only. It cannot reset a password, unlock an account, raise a ticket or approve anything, and it has not done any of those things.",
      "I can show you the steps from the demo policy, or prepare a summary for IT.",
    ],
    source: "ResolveIT guided help",
    options: [
      { label: "Show password reset steps", next: "signin.forgot" },
      { label: "Show account lockout help", next: "signin.locked" },
      { label: "Prepare a summary for IT", next: "general.unresolved" },
    ],
  },
  {
    id: "general.credential-offer",
    scenario: null,
    layout: "list",
    paragraphs: [
      "Please do not share passwords, one-time codes or verification codes with anyone, including this assistant. I did not send that message anywhere, and it is not stored.",
      "If it was a real credential, treat it as exposed: reset it and tell the IT service desk. ResolveIT will never ask you for it.",
    ],
    caution: "Remove the credential from anywhere else you pasted it.",
    source: `${POLICY} · item 1 and the credential rule`,
    options: [
      { label: "Show password reset steps", next: "signin.forgot" },
      { label: "Prepare a summary for IT", next: "general.unresolved" },
    ],
  },

  // Sign-in and password (policy items 1 and 2).
  {
    id: "signin.start",
    scenario: "signin",
    layout: "list",
    paragraphs: [
      "I can help work out what is stopping you from signing in. Which of these best describes the problem?",
    ],
    source: `${POLICY} · items 1 and 2`,
    options: [
      { label: "I've forgotten my password", next: "signin.forgot" },
      { label: "My account is locked", next: "signin.locked" },
      { label: "I'm not receiving a verification code", next: "signin.nocode" },
      { label: "I'm getting a different error", next: "signin.other" },
    ],
  },
  {
    id: "signin.forgot",
    scenario: "signin",
    layout: "pills",
    paragraphs: ["According to the demo policy, you reset your password yourself with the self-service portal."],
    steps: [
      "Use the self-service portal named in the demo policy.",
      "Keep your registered mobile phone with you: the verification code is sent there.",
      "Choose a password of at least 14 characters. Passwords expire every 90 days.",
    ],
    caution: "Never share your password or the verification code with anyone, including this assistant.",
    source: `${POLICY} · item 1`,
    fictional: [SELF_SERVICE],
    options: RESOLUTION,
  },
  {
    id: "signin.locked",
    scenario: "signin",
    layout: "pills",
    paragraphs: [
      "According to the demo policy, locked accounts unlock automatically after 15 minutes.",
      "Is your account still locked after waiting?",
    ],
    steps: ["Stop trying to sign in for 15 minutes.", "Then try signing in again."],
    source: `${POLICY} · item 2`,
    options: [
      { label: "No, I can sign in", next: "general.resolved" },
      { label: "Yes, still locked", next: "signin.locked-urgent" },
    ],
  },
  {
    id: "signin.locked-urgent",
    scenario: "signin",
    layout: "pills",
    paragraphs: ["Is it urgent?"],
    source: `${POLICY} · item 2`,
    options: [
      { label: "Yes, it's urgent", next: "signin.locked-call" },
      { label: "No, it can wait", next: "general.unresolved" },
    ],
  },
  {
    id: "signin.locked-call",
    scenario: "signin",
    layout: "pills",
    paragraphs: ["The demo policy says that if it is urgent, call the service desk on extension 4357."],
    source: `${POLICY} · item 2`,
    fictional: [DESK_EXTENSION],
    options: RESOLUTION,
  },
  {
    id: "signin.nocode",
    scenario: "signin",
    layout: "list",
    handoff: true,
    paragraphs: [
      "The demo policy only says that the verification code goes to your registered mobile phone. It does not cover codes that are missing or late. " +
        GAP_NOTE,
    ],
    caution: "Never ask anyone for a code, and never share yours.",
    source: `${POLICY} · item 1 (no guidance for this problem)`,
    fictional: [DESK_EXTENSION, HELPDESK],
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },
  {
    id: "signin.other",
    scenario: "signin",
    layout: "list",
    handoff: true,
    paragraphs: ["The demo policy does not cover other sign-in errors. " + GAP_NOTE],
    source: `${POLICY} · items 1 and 2 (no guidance for this problem)`,
    fictional: [DESK_EXTENSION, HELPDESK],
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },

  // VPN (policy item 3).
  {
    id: "vpn.start",
    scenario: "vpn",
    layout: "pills",
    paragraphs: ["Have you already installed the VPN client, Halcyon Connect?"],
    source: `${POLICY} · item 3`,
    fictional: [HALCYON_CONNECT],
    options: [
      { label: "Not yet", next: "vpn.install" },
      { label: "Yes, it's installed", next: "vpn.signin" },
    ],
  },
  {
    id: "vpn.install",
    scenario: "vpn",
    layout: "pills",
    paragraphs: ["According to the demo policy, you install Halcyon Connect from the Company Portal app."],
    steps: [
      "Install Halcyon Connect from the Company Portal app.",
      "Sign in with your work email address.",
      "Approve the multi-factor authentication prompt.",
    ],
    caution: "Never share a multi-factor code or approve a prompt you did not start.",
    source: `${POLICY} · item 3`,
    fictional: [HALCYON_CONNECT, COMPANY_PORTAL],
    options: RESOLUTION,
  },
  {
    id: "vpn.signin",
    scenario: "vpn",
    layout: "list",
    paragraphs: [
      "Sign in to Halcyon Connect with your work email address, then approve the multi-factor authentication prompt. How did that go?",
    ],
    source: `${POLICY} · item 3`,
    fictional: [HALCYON_CONNECT],
    options: [
      { label: "I approved it and I'm connected", next: "general.resolved" },
      { label: "I didn't receive a prompt", next: "vpn.gap" },
      { label: "I approved it but it still won't connect", next: "vpn.gap" },
    ],
  },
  {
    id: "vpn.gap",
    scenario: "vpn",
    layout: "list",
    handoff: true,
    paragraphs: [
      "The demo policy covers installing, signing in and approving the multi-factor prompt. It does not cover prompts that do not arrive or connections that fail. " +
        GAP_NOTE,
    ],
    source: `${POLICY} · item 3 (no guidance for this problem)`,
    fictional: [DESK_EXTENSION, HELPDESK],
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },

  // Software (policy item 4).
  {
    id: "software.start",
    scenario: "software",
    layout: "pills",
    paragraphs: ["Software requests need line-manager approval. Do you already have your manager's approval?"],
    source: `${POLICY} · item 4`,
    options: [
      { label: "Yes, I have approval", next: "software.request" },
      { label: "Not yet", next: "software.approval" },
    ],
  },
  {
    id: "software.request",
    scenario: "software",
    layout: "pills",
    paragraphs: ["According to the demo policy, you request new software through the Company Portal app."],
    steps: [
      "Make the request in the Company Portal app.",
      "Requests are fulfilled within 2 business days.",
    ],
    caution: "ResolveIT cannot submit the request for you, and the policy describes no faster route.",
    source: `${POLICY} · item 4`,
    fictional: [COMPANY_PORTAL],
    options: RESOLUTION,
  },
  {
    id: "software.approval",
    scenario: "software",
    layout: "pills",
    paragraphs: ["The demo policy says software requests need line-manager approval, so start there."],
    steps: [
      "Ask your line manager to approve the software.",
      "Then request it through the Company Portal app.",
      "Requests are fulfilled within 2 business days.",
    ],
    caution: "ResolveIT cannot approve or submit the request for you.",
    source: `${POLICY} · item 4`,
    fictional: [COMPANY_PORTAL],
    options: RESOLUTION,
  },

  // Laptop (policy item 5).
  {
    id: "laptop.start",
    scenario: "laptop",
    layout: "pills",
    paragraphs: ["Have you already raised a hardware ticket for the laptop?"],
    source: `${POLICY} · item 5`,
    options: [
      { label: "No, not yet", next: "laptop.ticket" },
      { label: "Yes, I have", next: "laptop.desk" },
    ],
  },
  {
    id: "laptop.ticket",
    scenario: "laptop",
    layout: "pills",
    paragraphs: ["According to the demo policy, you raise a hardware ticket first, then bring the laptop to the IT desk."],
    steps: [
      "Raise a hardware ticket. The policy does not say where, and ResolveIT cannot raise one for you.",
      "Then bring the laptop to the IT desk on Floor 2 at head office.",
    ],
    caution: "Do not open the laptop or remove its battery yourself.",
    source: `${POLICY} · item 5`,
    options: RESOLUTION,
  },
  {
    id: "laptop.desk",
    scenario: "laptop",
    layout: "pills",
    paragraphs: ["The next step in the demo policy is to bring the laptop to the IT desk on Floor 2 at head office."],
    caution: "Do not open the laptop or remove its battery yourself.",
    source: `${POLICY} · item 5`,
    options: RESOLUTION,
  },

  // Phishing (policy item 6).
  {
    id: "phishing.start",
    scenario: "phishing",
    layout: "pills",
    paragraphs: ["Have you clicked a link or opened an attachment in the email?"],
    source: `${POLICY} · item 6`,
    options: [
      { label: "No, I haven't", next: "phishing.report" },
      { label: "Yes, I did", next: "phishing.clicked" },
    ],
  },
  {
    id: "phishing.report",
    scenario: "phishing",
    layout: "pills",
    paragraphs: ["According to the demo policy, report a suspicious email like this."],
    steps: [
      "Forward the email as an attachment to the phishing mailbox named in the demo policy.",
      "Then delete it.",
      "Do not click links or open attachments.",
    ],
    caution: "ResolveIT cannot forward or delete the email for you.",
    source: `${POLICY} · item 6`,
    fictional: [PHISHING_MAILBOX],
    options: RESOLUTION,
  },
  {
    id: "phishing.clicked",
    scenario: "phishing",
    layout: "list",
    handoff: true,
    paragraphs: [
      "The demo policy does not cover what to do after a link or attachment has been opened. " + GAP_NOTE,
      "Until you have spoken to IT, do not enter a password or code on any page the email led to.",
    ],
    source: `${POLICY} · item 6 (no guidance for this problem)`,
    fictional: [DESK_EXTENSION, HELPDESK],
    options: [{ label: "Choose another topic", next: "general.topics" }],
  },

  // Service desk hours (policy items 2 and 7).
  {
    id: "hours.start",
    scenario: "hours",
    layout: "pills",
    paragraphs: ["Is this a business-critical outage?"],
    source: `${POLICY} · item 7`,
    options: [
      { label: "Yes, it's business-critical", next: "hours.critical" },
      { label: "No, it can wait", next: "hours.routine" },
    ],
  },
  {
    id: "hours.critical",
    scenario: "hours",
    layout: "pills",
    paragraphs: ["According to the demo policy, how you reach IT depends on the time."],
    steps: [
      "08:00 to 18:00 UK time, Monday to Friday: call the service desk on extension 4357.",
      "Outside those hours: call the on-call line on extension 4300, for business-critical outages only.",
    ],
    source: `${POLICY} · item 7`,
    fictional: [DESK_EXTENSION, ONCALL_EXTENSION],
    options: RESOLUTION,
  },
  {
    id: "hours.routine",
    scenario: "hours",
    layout: "pills",
    paragraphs: [
      "The service desk is open 08:00 to 18:00 UK time, Monday to Friday, on extension 4357. The on-call line, extension 4300, is for business-critical outages only, so do not use it for routine problems.",
    ],
    source: `${POLICY} · item 7`,
    fictional: [DESK_EXTENSION, ONCALL_EXTENSION],
    options: RESOLUTION,
  },
);

export const SCENARIOS: readonly Scenario[] = [
  {
    id: "signin",
    title: "Can't sign in or forgot my password",
    blurb: "Passwords, locked accounts and verification codes",
    start: "signin.start",
    hints: /\b(?:password|passcode|log\s?in|login|sign\s?in|locked|lockout|account|verification|mfa|2fa|authenticator)\b/i,
  },
  {
    id: "vpn",
    title: "Connect to the VPN",
    blurb: "Remote access from home or on the move",
    start: "vpn.start",
    hints: /\b(?:vpn|remote access|halcyon connect|work from home|from home)\b/i,
  },
  {
    id: "software",
    title: "Install or request software",
    blurb: "Approval and delivery of new applications",
    start: "software.start",
    hints: /\b(?:software|install|installing|licen[cs]e|application)\b/i,
  },
  {
    id: "laptop",
    title: "Laptop fault or replacement",
    blurb: "Hardware tickets and the IT desk",
    start: "laptop.start",
    hints: /\b(?:laptop|notebook|screen|keyboard|battery|hardware|cracked|broken)\b/i,
  },
  {
    id: "phishing",
    title: "Suspicious email",
    blurb: "Spot it, report it, stay safe",
    start: "phishing.start",
    hints: /\b(?:phish|phishing|suspicious|scam|spam|spoof|malicious)/i,
  },
  {
    id: "hours",
    title: "Service desk hours and urgent help",
    blurb: "When and how to reach IT",
    start: "hours.start",
    hints: /\b(?:hours|opening|on-?call|urgent|outage|weekend|saturday|sunday|after hours)\b/i,
  },
];

export function getNode(id: string): GuidedNode {
  const node = GUIDED_NODES[id];
  if (!node) {
    // A broken link in the reviewed content is a programming error; the unit tests check every link.
    throw new Error(`Unknown guided node: ${id}`);
  }
  return node;
}

export function getScenario(id: ScenarioId): Scenario {
  const scenario = SCENARIOS.find((candidate) => candidate.id === id);
  if (!scenario) {
    throw new Error(`Unknown guided scenario: ${id}`);
  }
  return scenario;
}

/** The scenario whose hint words appear most often in a typed question, or null. Ties go to the earlier scenario. */
export function suggestScenario(text: string): ScenarioId | null {
  let best: { id: ScenarioId; hits: number } | null = null;
  for (const scenario of SCENARIOS) {
    const hits = text.match(new RegExp(scenario.hints.source, "gi"))?.length ?? 0;
    if (hits > 0 && (best === null || hits > best.hits)) {
      best = { id: scenario.id, hits };
    }
  }
  return best?.id ?? null;
}

/** The node as plain text, for the history sent when an employee then asks the AI a follow-up question. */
export function guidedHistoryText(node: GuidedNode): string {
  const steps = (node.steps ?? []).map((step, index) => `${index + 1}. ${step}`);
  return [...node.paragraphs, ...steps].join("\n");
}
