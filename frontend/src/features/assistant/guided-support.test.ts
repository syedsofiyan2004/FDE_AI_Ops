import { describe, expect, it } from "vitest";

import seedPolicy from "../../../../backend/app/modules/prompts/seed_data.py?raw";

import {
  GUIDED_NODES,
  SCENARIOS,
  getNode,
  guidedHistoryText,
  suggestScenario,
  type GuidedNode,
} from "@/features/assistant/guided-support";

const allNodes = Object.values(GUIDED_NODES);

function textOf(node: GuidedNode): string {
  return [...node.paragraphs, ...(node.steps ?? []), node.caution ?? ""].join(" ");
}

function fictionalNames(node: GuidedNode): string[] {
  return (node.fictional ?? []).map((reference) => reference.name);
}

describe("guided content structure", () => {
  it("has a node for every option and every scenario start, and every node offers a way forward", () => {
    for (const node of allNodes) {
      expect(node.options.length, node.id).toBeGreaterThan(0);
      for (const option of node.options) {
        expect(GUIDED_NODES[option.next], `${node.id} -> ${option.next}`).toBeDefined();
      }
    }
    for (const scenario of SCENARIOS) {
      expect(GUIDED_NODES[scenario.start], scenario.id).toBeDefined();
      expect(getNode(scenario.start).scenario).toBe(scenario.id);
    }
    expect(SCENARIOS.map((scenario) => scenario.id)).toEqual(["signin", "vpn", "software", "laptop", "phishing", "hours"]);
  });

  it("reaches every node from the topic list", () => {
    const seen = new Set<string>();
    const queue = ["general.topics", "general.action-request", "general.credential-offer"];
    while (queue.length > 0) {
      const id = queue.pop();
      if (id === undefined || seen.has(id)) continue;
      seen.add(id);
      queue.push(...getNode(id).options.map((option) => option.next));
    }
    expect([...seen].sort()).toEqual(allNodes.map((node) => node.id).sort());
  });

  it("never contains a link or a claim that ResolveIT performed an action", () => {
    for (const node of allNodes) {
      const text = textOf(node);
      expect(text, node.id).not.toMatch(/https?:|www\./i);
      expect(text, node.id).not.toMatch(/\bI(?:'ve| have| will|'ll)\s+(?:just\s+)?(?:reset|raised|created|unlocked|submitted|sent|opened|approved)\b/i);
    }
  });

  it("labels every invented service, address and extension as fictional on the node that mentions it", () => {
    const rules: [RegExp, string][] = [
      [/company portal/i, "Company Portal app"],
      [/halcyon connect/i, "Halcyon Connect"],
      [/\b4357\b/, "Extension 4357"],
      [/\b4300\b/, "Extension 4300"],
      [/self-service portal/i, "selfservice.halcyon-freight.example"],
      [/phishing mailbox/i, "phishing@halcyon-freight.example"],
      [/helpdesk address/i, "helpdesk.halcyon-freight.example"],
    ];
    for (const node of allNodes) {
      for (const [pattern, name] of rules) {
        if (pattern.test(textOf(node))) {
          expect(fictionalNames(node), `${node.id} mentions ${name}`).toContain(name);
        }
      }
      for (const reference of node.fictional ?? []) {
        expect(reference.note.length, reference.name).toBeGreaterThan(20);
      }
    }
  });

  it("sends a gap in the policy to a handoff with a support summary instead of guessing", () => {
    const gaps = allNodes.filter((node) => /no guidance for this problem/.test(node.source));
    expect(gaps.map((node) => node.id).sort()).toEqual(
      ["phishing.clicked", "signin.nocode", "signin.other", "vpn.gap"],
    );
    for (const node of gaps) {
      expect(node.handoff, node.id).toBe(true);
      expect(textOf(node), node.id).toMatch(/does not cover/);
    }
    expect(getNode("general.unresolved").handoff).toBe(true);
  });

  it("makes the history text of a node readable for a later AI question", () => {
    expect(guidedHistoryText(getNode("signin.locked"))).toContain("unlock automatically after 15 minutes");
    expect(guidedHistoryText(getNode("laptop.ticket"))).toMatch(/^According to .*\n1\. Raise a hardware ticket\./);
  });
});

describe("guided content matches the reviewed policy", () => {
  const guidedText = allNodes.map((node) => `${textOf(node)} ${fictionalNames(node).join(" ")}`).join(" ");
  const facts = [
    "15 minutes",
    "14 characters",
    "90 days",
    "2 business days",
    "Floor 2",
    "4357",
    "4300",
    "Halcyon Connect",
    "Company Portal",
    "selfservice.halcyon-freight.example",
    "helpdesk.halcyon-freight.example",
    "phishing@halcyon-freight.example",
    "08:00 to 18:00",
  ];

  it.each(facts)("%s appears in both the seeded policy and the guided content", (fact) => {
    expect(seedPolicy.replace(/\\\r?\n/g, "")).toContain(fact);
    expect(guidedText).toContain(fact);
  });
});

describe("suggesting a guided topic for a typed question", () => {
  it.each([
    ["I can't log in to my work account", "signin"],
    ["How do I connect to the VPN from home?", "vpn"],
    ["I need to install new software", "software"],
    ["My laptop screen is cracked", "laptop"],
    ["I got a suspicious email that looks like phishing", "phishing"],
    ["Who do I call after hours for an outage?", "hours"],
  ])("%s -> %s", (question, expected) => {
    expect(suggestScenario(question)).toBe(expected);
  });

  it("offers nothing when no topic words appear", () => {
    expect(suggestScenario("What is the weather like?")).toBeNull();
    expect(suggestScenario("")).toBeNull();
  });
});
