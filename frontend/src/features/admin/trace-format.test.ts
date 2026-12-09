import { beforeEach, describe, expect, it } from "vitest";

import {
  advancedFilterCount, defaultFilters, describeFilters, rememberSearch, resultsPath, type TraceFilters,
} from "@/features/admin/trace-format";

const filters = (overrides: Partial<TraceFilters>): TraceFilters => ({ ...defaultFilters, ...overrides });

describe("describeFilters", () => {
  it("always names the time range, outcome, source and result limit", () => {
    expect(describeFilters(defaultFilters)).toEqual(["Last hour", "Any outcome", "Any source", "Up to 20 results"]);
  });

  it("lists every advanced value so none is hidden in the closed panel", () => {
    const parts = describeFilters(filters({
      range: "24h", outcome: "failed", source: "admin_playground", minDuration: "1500", maxDuration: "9000",
      promptKey: "employee-it-support", promptVersion: "2", configVersion: "3", limit: "50",
    }));
    expect(parts).toEqual([
      "Last 24 hours", "Outcome: Failed", "Source: Admin playground", "Latency at least 1500 ms",
      "Latency at most 9000 ms", "Prompt: employee-it-support", "Prompt version: v2", "Configuration: v3", "Up to 50 results",
    ]);
  });
});

describe("advancedFilterCount", () => {
  it("counts only filters that live in the More filters panel", () => {
    expect(advancedFilterCount(filters({ outcome: "failed", source: "employee_assistant" }))).toBe(0);
    expect(advancedFilterCount(filters({ minDuration: "5", promptKey: "x-y", limit: "50" }))).toBe(3);
  });
});

describe("remembered search", () => {
  beforeEach(() => window.sessionStorage.clear());

  it("opens the default search when nothing was remembered", () => {
    expect(resultsPath()).toBe("/admin/traces");
  });

  it("restores the last applied filters for Back to results", () => {
    rememberSearch(filters({ range: "24h", outcome: "failed", limit: "50" }));
    expect(resultsPath()).toBe("/admin/traces?range=24h&outcome=failed&limit=50");
  });

  it("ignores unknown values in storage instead of trusting them", () => {
    window.sessionStorage.setItem("aiops.trace-search", "?outcome=<script>&range=forever&limit=9999&source=employee_assistant");
    expect(resultsPath()).toBe("/admin/traces?source=employee_assistant");
  });
});
