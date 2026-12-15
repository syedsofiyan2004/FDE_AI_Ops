// Keep backtick spans intact and only unwrap paired bold markers around ordinary text.
const CODE_OR_BOLD = /(?<![\\`])(`+)(?!`).*?(?<!`)\1(?!`)|(?<![\\*\p{L}\p{N}_])\*\*([^*`\s](?:[^*`\r\n]*[^*`\s])?)(?<!\\)\*\*(?![*\p{L}\p{N}_])/gsu;

const POLICY_TAG = String.raw`\[TE-\d{2}(?:[ \t]*[,;][ \t]*TE-\d{2})*\]`;
const POLICY_TAGS = String.raw`${POLICY_TAG}(?:[ \t]*(?:[,;][ \t]*)?${POLICY_TAG})*`;
const POLICY_CITATION = String.raw`(?:\([ \t]*${POLICY_TAGS}[ \t]*\)|${POLICY_TAGS})`;
const SOURCE_LINE = new RegExp(
  String.raw`^[ \t]*(?:(?:sources?|references?)[ \t]*:[ \t]*|see[ \t]+)?${POLICY_CITATION}[ \t]*\.?[ \t]*(?:\r?\n|$)`,
  "gim",
);
const INLINE_CITATION = new RegExp(String.raw`(?<![ \t])[ \t]*${POLICY_CITATION}[ \t]*`, "gi");

/** Clean up common emphasis at display time without interpreting the reply as HTML. */
export function formatModelReply(reply: string): string {
  return reply.replace(CODE_OR_BOLD, (match: string, _fence: string | undefined, bold: string | undefined) => bold ?? match);
}

const SOURCE_LABELS = /[ \t]*\[\s*(S\d{1,3}(?:\s*[,;]\s*S\d{1,3})*)\s*\]/giu;

/** Show verified source labels as the numbers of the Sources list and drop labels that were not verified. */
export function formatSourceLabels(reply: string, verified: ReadonlySet<string>): string {
  return reply.replace(SOURCE_LABELS, (_match: string, group: string) => {
    const numbers = group.split(/\s*[,;]\s*/u)
      .map((label) => label.toUpperCase())
      .filter((label, index, all) => verified.has(label) && all.indexOf(label) === index)
      .map((label) => label.slice(1));
    return numbers.length ? ` [${numbers.join(", ")}]` : "";
  });
}

/** Hide internal policy citations from the employee view, without changing the model reply. */
export function formatPolicyReply(reply: string): string {
  return formatModelReply(reply).replace(SOURCE_LINE, "").replace(INLINE_CITATION, (citation: string, start: number, text: string) => {
    const before = text.charAt(start - 1);
    const after = text.charAt(start + citation.length);
    return before && after && !/[\r\n([{]/u.test(before) && !/[\r\n.,;:!?)}\]]/u.test(after) ? " " : "";
  });
}
