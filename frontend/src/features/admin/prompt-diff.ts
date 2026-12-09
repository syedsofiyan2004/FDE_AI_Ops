export interface DiffLine {
  text: string;
  changed: boolean;
}

export interface LineDiff {
  left: DiffLine[];
  right: DiffLine[];
  removed: number;
  added: number;
}

/** Beyond this many line pairs the exact diff is skipped to keep the page responsive. */
const MAX_CELLS = 4_000_000;

/**
 * A line-level diff of two saved prompt texts (longest common subsequence). Lines present on one side only
 * are marked `changed`. If the texts are too large for an exact diff, lines are compared by position instead,
 * which can only over-report changes, never hide one.
 */
export function diffLines(leftText: string, rightText: string): LineDiff {
  const a = leftText.split("\n");
  const b = rightText.split("\n");
  const n = a.length;
  const m = b.length;
  const left: DiffLine[] = [];
  const right: DiffLine[] = [];

  if (n * m > MAX_CELLS) {
    for (let index = 0; index < Math.max(n, m); index += 1) {
      const l = a[index];
      const r = b[index];
      if (l !== undefined) left.push({ text: l, changed: l !== r });
      if (r !== undefined) right.push({ text: r, changed: l !== r });
    }
  } else {
    const width = m + 1;
    const table = new Uint32Array((n + 1) * width);
    for (let i = n - 1; i >= 0; i -= 1) {
      for (let j = m - 1; j >= 0; j -= 1) {
        const down = table[(i + 1) * width + j] ?? 0;
        const across = table[i * width + j + 1] ?? 0;
        table[i * width + j] = a[i] === b[j] ? (table[(i + 1) * width + j + 1] ?? 0) + 1 : Math.max(down, across);
      }
    }
    let i = 0;
    let j = 0;
    while (i < n && j < m) {
      const l = a[i] ?? "";
      const r = b[j] ?? "";
      if (l === r) {
        left.push({ text: l, changed: false });
        right.push({ text: r, changed: false });
        i += 1;
        j += 1;
      } else if ((table[(i + 1) * width + j] ?? 0) >= (table[i * width + j + 1] ?? 0)) {
        left.push({ text: l, changed: true });
        i += 1;
      } else {
        right.push({ text: r, changed: true });
        j += 1;
      }
    }
    for (; i < n; i += 1) left.push({ text: a[i] ?? "", changed: true });
    for (; j < m; j += 1) right.push({ text: b[j] ?? "", changed: true });
  }

  return {
    left, right,
    removed: left.filter(({ changed }) => changed).length,
    added: right.filter(({ changed }) => changed).length,
  };
}
