import { describe, expect, it } from "vitest";

import { formatModelReply, formatPolicyReply, formatSourceLabels } from "@/lib/model-reply";

describe("formatSourceLabels", () => {
  it("shows verified labels as source numbers and drops unverified ones", () => {
    const verified = new Set(["S1", "S3"]);
    expect(formatSourceLabels("Up to 70 EUR per full day [S1]. Hotels differ [S2, S3]. Unknown [S9].", verified))
      .toBe("Up to 70 EUR per full day [1]. Hotels differ [3]. Unknown.");
  });

  it("leaves text without source labels unchanged", () => {
    expect(formatSourceLabels("No labels here [note].", new Set())).toBe("No labels here [note].");
  });
});

describe("formatModelReply", () => {
  it("removes bold markers without changing policy text or paragraph breaks", () => {
    expect(formatModelReply("Up to **70 EUR** on a full travel day **[TE-06]**.\n\n**Keep receipts.**"))
      .toBe("Up to 70 EUR on a full travel day [TE-06].\n\nKeep receipts.");
  });

  it("preserves literal, escaped, and unmatched asterisks", () => {
    const text = String.raw`2**3**2, \**literal**, and **unfinished`;
    expect(formatModelReply(text)).toBe(text);
    expect(formatModelReply(String.raw`**literal closing \**`)).toBe(String.raw`**literal closing \**`);
  });

  it("preserves bold-like syntax inside literal code", () => {
    const code = "Use `**literal**`.\n```\n**example**\n```";
    expect(formatModelReply(`${code}\n**Summary**`)).toBe(`${code}\nSummary`);
  });

  it("leaves an ordinary plain-text answer unchanged", () => {
    expect(formatModelReply("Up to 70 EUR.\nSee [TE-06].")).toBe("Up to 70 EUR.\nSee [TE-06].");
  });

  it("does not interpret HTML or links", () => {
    expect(formatModelReply('**<b>70</b>** [source](https://example.test/)'))
      .toBe('<b>70</b> [source](https://example.test/)');
  });
});

describe("formatPolicyReply", () => {
  it("removes internal policy citations and bold markers without changing the amount or punctuation", () => {
    expect(formatPolicyReply("Employees on approved business trips **[TE-01]** can claim **70 EUR** for meals ([TE-06])."))
      .toBe("Employees on approved business trips can claim 70 EUR for meals.");
  });

  it("handles grouped citations and citation-only source lines without joining paragraphs", () => {
    expect(formatPolicyReply("Book flights and hotels [TE-03, TE-04].\nSources: [TE-03], [te-04]\n\nKeep receipts [TE-08][TE-09]."))
      .toBe("Book flights and hotels.\n\nKeep receipts.");
  });

  it("keeps other bracketed text and leaves a reply without policy tags alone", () => {
    const text = "Keep the [itemised receipt] for any expense of 25 EUR or more.\nSee [document A].";
    expect(formatPolicyReply(text)).toBe(text);
  });
});
