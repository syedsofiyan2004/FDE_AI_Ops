import { ChevronRight, LockKeyhole, ShieldCheck, Sparkles } from "lucide-react";
import type { ReactNode } from "react";

import { CopyButton } from "@/components/ui/copy-button";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import {
  getNode,
  getScenario,
  type FictionalReference,
  type GuidedNode,
  type GuidedOption,
} from "@/features/assistant/guided-support";
import { analyseReply } from "@/features/assistant/safety";
import type { AiTurn, GuidedTurn, UserTurn } from "@/features/assistant/turns";
import { cn } from "@/lib/utils";

function formatLatency(latencyMs: number): string {
  return `${(latencyMs / 1000).toFixed(1)} s`;
}

function Avatar({ kind }: { kind: "guided" | "ai" }) {
  const Icon = kind === "guided" ? ShieldCheck : Sparkles;
  return (
    <span
      aria-hidden="true"
      className={cn(
        "mt-1 grid size-8 shrink-0 place-items-center rounded-full border",
        kind === "guided" ? "border-info-border bg-info-soft text-primary" : "border-warning-border bg-warning-soft text-warning",
      )}
    >
      <Icon className="size-4" />
    </span>
  );
}

export function ReferenceLine({ traceId, testId }: { traceId: string; testId: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <span className="text-xs font-medium text-muted-foreground">Reference ID</span>
      <code data-testid={testId} className="rounded bg-muted px-1.5 py-0.5 text-xs break-all select-all">{traceId}</code>
      <CopyButton value={traceId} />
    </div>
  );
}

/** A choice the employee made, a message they typed, or a message that was withheld before it left the browser. */
export function UserBubble({ turn }: { turn: UserTurn }) {
  if (turn.variant === "withheld") {
    return (
      <div className="ml-auto flex max-w-[88%] items-start gap-2 rounded-2xl rounded-br-sm border border-dashed border-warning-border bg-warning-soft px-4 py-2.5 text-sm text-warning sm:max-w-[75%]">
        <LockKeyhole className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span>
          <span className="sr-only">You typed: </span>
          Message not sent. It looked like it contained a password or code.
        </span>
      </div>
    );
  }
  return (
    <div className="ml-auto max-w-[88%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap text-primary-foreground shadow-xs sm:max-w-[75%]">
      <span className="sr-only">{turn.variant === "choice" ? "You chose: " : "You asked: "}</span>
      {turn.content}
    </div>
  );
}

/** Compact "ResolveIT is working" bubble. Its status text is the only `status` role on the page. */
export function ThinkingBubble() {
  return (
    <div className="flex gap-3">
      <Avatar kind="ai" />
      <div className="flex items-center gap-3 rounded-2xl rounded-tl-sm border border-l-4 border-l-warning bg-card px-4 py-3 shadow-xs">
        <span aria-hidden="true" className="flex items-center gap-1">
          {[0, 1, 2].map((dot) => (
            <span
              key={dot}
              className="size-1.5 rounded-full bg-warning motion-safe:animate-bounce"
              style={{ animationDelay: `${dot * 150}ms` }}
            />
          ))}
        </span>
        <p role="status" className="text-sm text-muted-foreground">
          Generating an answer. This can take up to a minute.
        </p>
      </div>
    </div>
  );
}

/** Quick replies. Pills for short confirmations, full-width rows for a choice between situations. */
export function ReplyOptions({ options, layout, onChoose }: {
  options: readonly GuidedOption[];
  layout: "list" | "pills";
  onChoose: (option: GuidedOption) => void;
}) {
  return (
    <div
      role="group"
      aria-label="Reply options"
      data-latest-options=""
      className={cn(layout === "list" ? "flex flex-col gap-2" : "flex flex-wrap gap-2")}
    >
      {options.map((option) => (
        <button
          key={`${option.label}:${option.next}`}
          type="button"
          data-reply-option=""
          onClick={() => onChoose(option)}
          className={cn(
            "inline-flex items-center justify-between gap-3 border bg-card text-left text-sm font-medium shadow-xs transition-[border-color,background-color,transform] duration-150 hover:border-primary/60 hover:bg-accent motion-safe:active:translate-y-px",
            layout === "list" ? "w-full rounded-xl px-4 py-3" : "rounded-full px-4 py-2",
          )}
        >
          {option.label}
          {layout === "list" ? <ChevronRight className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" /> : null}
        </button>
      ))}
    </div>
  );
}

function FictionalNote({ references }: { references: readonly FictionalReference[] }) {
  return (
    <div className="rounded-lg border border-warning-border bg-warning-soft px-3 py-2 text-xs text-foreground" data-testid="fictional-references">
      <p className="font-semibold text-warning">Fictional in this demonstration</p>
      <ul className="mt-1 space-y-1">
        {references.map((reference) => (
          <li key={reference.name}>
            <code className="rounded bg-card px-1 py-0.5 font-mono break-all">{reference.name}</code>{" "}
            <span className="text-muted-foreground">{reference.note}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function SupportSummaryPanel({ summary }: { summary: string }) {
  return (
    <section aria-label="Support summary" className="space-y-2 rounded-xl border bg-muted/60 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Support summary</h3>
        <CopyButton value={summary} label="Copy support summary" copiedMessage="Support summary copied." />
      </div>
      <pre data-testid="support-summary" className="font-sans text-xs leading-relaxed break-words whitespace-pre-wrap">{summary}</pre>
      <p className="text-xs text-muted-foreground">
        Nothing has been sent. ResolveIT has no ticketing or account connection in this demonstration, so this summary
        is yours to give to IT.
      </p>
    </section>
  );
}

export function GuidedMessage({ turn, latest, onChoose }: {
  turn: GuidedTurn;
  latest: boolean;
  onChoose: (option: GuidedOption) => void;
}) {
  const node: GuidedNode = getNode(turn.nodeId);
  return (
    <article aria-label="Guided help" className="flex gap-3" data-testid="guided-message">
      <Avatar kind="guided" />
      <div className="min-w-0 flex-1 space-y-3">
        <div className="space-y-3 rounded-2xl rounded-tl-sm border border-l-4 border-l-primary bg-card px-4 py-3.5 shadow-xs">
          <StatusPill tone="info">
            <ShieldCheck className="size-3" aria-hidden="true" />
            Guided help · reviewed demo policy · no AI
          </StatusPill>
          <div className="space-y-2 text-[0.9375rem] leading-relaxed">
            {node.paragraphs.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
          </div>
          {node.steps ? (
            <ol className="list-decimal space-y-1.5 pl-5 text-[0.9375rem] leading-relaxed marker:font-semibold marker:text-primary">
              {node.steps.map((step) => <li key={step}>{step}</li>)}
            </ol>
          ) : null}
          {node.caution ? (
            <p className="flex items-start gap-2 rounded-lg bg-secondary px-3 py-2 text-sm text-secondary-foreground">
              <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              {node.caution}
            </p>
          ) : null}
          {node.fictional?.length ? <FictionalNote references={node.fictional} /> : null}
          {turn.summary ? <SupportSummaryPanel summary={turn.summary} /> : null}
          <details className="text-xs text-muted-foreground">
            <summary className="w-fit cursor-pointer rounded py-1 select-none hover:text-foreground">About this guidance</summary>
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
              <dt>Source</dt>
              <dd data-testid="guided-source" className="text-foreground">{node.source}</dd>
              <dt>Method</dt>
              <dd className="text-foreground">Fixed, reviewed content. No AI model was used.</dd>
              <dt>Reference ID</dt>
              <dd className="text-foreground">None, because no AI request was made.</dd>
            </dl>
          </details>
        </div>
        {latest ? <ReplyOptions options={node.options} layout={node.layout} onChoose={onChoose} /> : null}
      </div>
    </article>
  );
}

function ReplyText({ text }: { text: string }): ReactNode {
  return analyseReply(text).segments.map((segment, index) =>
    segment.fictional ? (
      <span key={index}>
        <mark className="rounded bg-warning-soft px-1 font-mono text-[0.85em] break-all text-foreground">{segment.text}</mark>
        <span className="sr-only"> (fictional example address, not a working service)</span>
        <span aria-hidden="true" className="ml-1 rounded border border-warning-border px-1 text-[0.625rem] font-semibold tracking-wide text-warning uppercase">
          fictional
        </span>
      </span>
    ) : (
      <span key={index}>{segment.text}</span>
    ),
  );
}

export function AiMessage({ turn, latest, onChoose }: {
  turn: AiTurn;
  latest: boolean;
  onChoose: (option: GuidedOption) => void;
}) {
  const { meta } = turn;
  const analysis = analyseReply(turn.content);
  const quickReplies: GuidedOption[] = [
    { label: "That solved it", next: "general.resolved" },
    { label: "I still need help", next: "general.unresolved" },
  ];
  if (turn.suggested) {
    const scenario = getScenario(turn.suggested);
    quickReplies.push({ label: `Guided help: ${scenario.title}`, next: scenario.start });
  }
  return (
    <article aria-label="AI-generated answer" className="flex gap-3" data-testid="ai-message">
      <Avatar kind="ai" />
      <div className="min-w-0 flex-1 space-y-3">
        <div className="space-y-3 rounded-2xl rounded-tl-sm border border-l-4 border-l-warning bg-card px-4 py-3.5 shadow-xs">
          <StatusPill tone="warning">
            <Sparkles className="size-3" aria-hidden="true" />
            AI-generated answer · may be inaccurate
          </StatusPill>
          <p className="text-[0.9375rem] leading-relaxed whitespace-pre-wrap"><ReplyText text={turn.content} /></p>
          {analysis.namesDemoService ? (
            <Notice tone="info" title="Demo references are fictional">
              <p>
                The synthetic policy behind this answer names services that do not exist here, such as a Company Portal,
                a self-service portal, a helpdesk and addresses ending in <code>.example</code>. Nothing in this answer is a
                working link or support service.
              </p>
            </Notice>
          ) : null}
          {analysis.mayClaimAction ? (
            <Notice tone="warning" title="Nothing was done for you">
              <p>If this answer says an action was taken, it was not. ResolveIT cannot reset passwords, unlock accounts or raise tickets.</p>
            </Notice>
          ) : null}
          {meta.finish_reason === "length" && (
            <Notice tone="warning" title="This answer may be cut short">
              <p>It reached the length limit. Ask a narrower question, or contact the IT service desk.</p>
            </Notice>
          )}
          <p className="text-xs text-muted-foreground">
            Guidance only. Nothing has been changed, requested or reported for you.
          </p>
          <div className="space-y-2 border-t pt-3">
            <ReferenceLine traceId={meta.trace_id} testId="reply-trace-id" />
            <details className="text-xs text-muted-foreground">
              <summary className="w-fit cursor-pointer rounded py-1 select-none hover:text-foreground">Technical details</summary>
              <dl className="mt-2 grid w-full grid-cols-[auto_1fr] gap-x-4 gap-y-1 sm:grid-cols-[auto_1fr_auto_1fr]">
                <dt>Prompt</dt>
                <dd data-testid="reply-prompt" className="text-foreground">
                  {meta.prompt.key} v{meta.prompt.version}
                </dd>
                <dt>Model</dt>
                <dd data-testid="reply-model" className="text-foreground">{meta.model}</dd>
                <dt>Latency</dt>
                <dd data-testid="reply-latency" className="text-foreground">{formatLatency(meta.latency_ms)}</dd>
                <dt>Tokens</dt>
                <dd data-testid="reply-tokens" className="text-foreground">
                  {meta.usage.input_tokens ?? "?"} in / {meta.usage.output_tokens ?? "?"} out
                </dd>
              </dl>
            </details>
          </div>
        </div>
        {latest ? <ReplyOptions options={quickReplies} layout="pills" onChoose={onChoose} /> : null}
      </div>
    </article>
  );
}
