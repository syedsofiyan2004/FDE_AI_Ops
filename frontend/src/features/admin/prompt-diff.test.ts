import { describe, expect, it } from "vitest";

import { diffLines } from "@/features/admin/prompt-diff";

describe("diffLines", () => {
  it("marks nothing as changed for identical text", () => {
    const diff = diffLines("one\ntwo\nthree", "one\ntwo\nthree");
    expect(diff.removed).toBe(0);
    expect(diff.added).toBe(0);
    expect(diff.left.every(({ changed }) => !changed)).toBe(true);
    expect(diff.right).toHaveLength(3);
  });

  it("marks only the replaced line on each side and keeps every line of both texts", () => {
    const diff = diffLines("keep\nat most five sentences\nend", "keep\nat most three sentences\nend");
    expect(diff.left.filter(({ changed }) => changed).map(({ text }) => text)).toEqual(["at most five sentences"]);
    expect(diff.right.filter(({ changed }) => changed).map(({ text }) => text)).toEqual(["at most three sentences"]);
    expect(diff.left.map(({ text }) => text)).toEqual(["keep", "at most five sentences", "end"]);
    expect(diff.right.map(({ text }) => text)).toEqual(["keep", "at most three sentences", "end"]);
    expect(diff.removed).toBe(1);
    expect(diff.added).toBe(1);
  });

  it("reports a pure insertion and a pure deletion", () => {
    const inserted = diffLines("a\nc", "a\nb\nc");
    expect(inserted.removed).toBe(0);
    expect(inserted.right.filter(({ changed }) => changed).map(({ text }) => text)).toEqual(["b"]);
    const deleted = diffLines("a\nb\nc", "a\nc");
    expect(deleted.added).toBe(0);
    expect(deleted.left.filter(({ changed }) => changed).map(({ text }) => text)).toEqual(["b"]);
  });

  it("over-reports rather than hides a change when the texts are too large for an exact diff", () => {
    const left = Array.from({ length: 2500 }, (_, index) => `line ${index}`).join("\n");
    const right = left.replace("line 1200", "line CHANGED");
    const diff = diffLines(left, right);
    expect(diff.left.some(({ text, changed }) => text === "line 1200" && changed)).toBe(true);
    expect(diff.right.some(({ text, changed }) => text === "line CHANGED" && changed)).toBe(true);
  });
});
