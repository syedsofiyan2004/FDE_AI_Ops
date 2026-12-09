/**
 * The copyable support summary. It is the honest substitute for raising a ticket: this demonstration has no
 * ticketing or account-reset integration, so the employee takes the summary to IT themselves.
 *
 * It holds only choices the employee made from fixed options, the reviewed policy items that were shown and any
 * genuine AI reference IDs. It never includes what the employee typed, so a credential that slipped into a
 * message cannot be copied into a ticket.
 */

export interface SummaryInput {
  topic: string;
  /** Labels of the options the employee picked, in order. */
  choices: readonly string[];
  /** Policy items shown to the employee, in order. */
  guidance: readonly string[];
  /** Reference IDs of AI-generated answers in this conversation. */
  references: readonly string[];
  now: Date;
}

function formatMoment(moment: Date): string {
  return moment.toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

export function buildSupportSummary({ topic, choices, guidance, references, now }: SummaryInput): string {
  const lines = [
    "ResolveIT support summary",
    "Synthetic demonstration: nothing here was sent to anyone, and no ticket or account change was made.",
    "",
    `Prepared: ${formatMoment(now)} (local time)`,
    `Topic: ${topic}`,
    "Choices made:",
    ...(choices.length > 0 ? choices.map((choice, index) => `  ${index + 1}. ${choice}`) : ["  None"]),
    `Guidance shown: ${guidance.length > 0 ? [...new Set(guidance)].join("; ") : "None"}`,
    `AI answer reference IDs: ${references.length > 0 ? references.join(", ") : "None (no AI answer was used)"}`,
    "Outcome: Not resolved. The employee asked for further help.",
    "",
    "Please describe the problem in your own words when you contact IT. Do not include passwords or codes.",
  ];
  return lines.join("\n");
}
