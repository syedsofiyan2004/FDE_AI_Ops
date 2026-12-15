import { Activity, LockKeyhole, Sparkles } from "lucide-react";
import type { ReactNode } from "react";

import { CopyButton } from "@/components/ui/copy-button";
import { Notice } from "@/components/ui/notice";
import type { AiTurn, UserTurn } from "@/features/assistant/turns";
import type { GroundingSummary, SourceReference } from "@/lib/api";
import { formatPolicyReply, formatSourceLabels } from "@/lib/model-reply";
import { cn } from "@/lib/utils";

function formatLatency(latencyMs: number): string {
  return `${(latencyMs / 1000).toFixed(1)} s`;
}

function Avatar() {
  return (
    <span aria-hidden="true" className="mt-1 grid size-8 shrink-0 place-items-center rounded-full border border-info-border bg-info-soft text-primary">
      <Sparkles className="size-4" />
    </span>
  );
}

/** The reference ID of a genuine execution, with copy and a direct link to its trace in Observability. */
function ReferenceLine({ traceId, testId }: { traceId: string; testId: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <span className="text-xs font-medium text-muted-foreground">Reference ID</span>
      <code data-testid={testId} className="rounded bg-muted px-1.5 py-0.5 text-xs break-all select-all">{traceId}</code>
      <CopyButton value={traceId} />
      <a href={`/admin/traces/${traceId}`} className="inline-flex items-center gap-1 text-xs font-medium text-primary underline-offset-4 hover:underline">
        <Activity className="size-3.5" aria-hidden="true" /> Investigate in Observability
      </a>
    </div>
  );
}

export function TechnicalDetails({ traceId, testId, children }: { traceId: string; testId: string; children?: ReactNode }) {
  return (
    <details className="text-xs text-muted-foreground">
      <summary className="w-fit cursor-pointer rounded py-1 font-medium select-none hover:text-foreground">Technical details</summary>
      <div className="mt-2 space-y-3">
        <ReferenceLine traceId={traceId} testId={testId} />
        {children}
      </div>
    </details>
  );
}

/** A message the person typed, or one withheld before it left the browser. */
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
      <span className="sr-only">You asked: </span>
      {turn.content}
    </div>
  );
}

export function ThinkingBubble() {
  return (
    <div className="flex gap-3">
      <Avatar />
      <div className="flex items-center gap-3 rounded-2xl rounded-tl-sm border bg-card px-4 py-3 shadow-xs">
        <span aria-hidden="true" className="flex items-center gap-1">
          {[0, 1, 2].map((dot) => (
            <span key={dot} className="size-1.5 rounded-full bg-primary motion-safe:animate-bounce" style={{ animationDelay: `${dot * 150}ms` }} />
          ))}
        </span>
        <p role="status" className="text-sm text-muted-foreground">Generating an answer…</p>
      </div>
    </div>
  );
}

const groundingNames: Record<GroundingSummary["status"], string> = {
  verified: "Each statement matches a listed source",
  partially_verified: "Some statements match a listed source",
  unverified: "Not verified against sources",
  abstained: "Not covered by the published documents",
  suppressed: "Answer withheld: not supported by the documents",
};

function SourceList({ title, sources, testId }: { title: string; sources: SourceReference[]; testId: string }) {
  return (
    <section aria-label={title} className="space-y-1.5" data-testid={testId}>
      <p className="text-xs font-semibold text-muted-foreground">{title}</p>
      <ol className="space-y-1.5">
        {sources.map((source) => (
          <li key={source.label} className="rounded-lg border bg-muted/50 px-3 py-2 text-sm">
            <details>
              <summary className="cursor-pointer list-none">
                <span className="mr-1.5 inline-flex min-w-6 justify-center rounded bg-info-soft px-1 text-xs font-semibold text-primary">{source.number}</span>
                <span className="font-medium">{source.document_title}</span>
                <span className="text-muted-foreground"> · {source.section.split(" > ").slice(-1)[0]} · version {source.document_version}, effective {source.effective_from}</span>
              </summary>
              <p className="mt-2 text-sm leading-relaxed whitespace-pre-wrap text-muted-foreground">{source.excerpt}</p>
            </details>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function AiMessage({ turn }: { turn: AiTurn }) {
  const { meta } = turn;
  const grounding = meta.grounding ?? null;
  const verified = new Set(grounding?.sources.map((source) => source.label) ?? []);
  const reply = formatPolicyReply(grounding ? formatSourceLabels(turn.content, verified) : turn.content);
  const withheld = grounding?.status === "suppressed" || grounding?.status === "abstained";
  return (
    <article aria-label="AI-generated answer" className="flex gap-3" data-testid="ai-message">
      <Avatar />
      <div className={cn("min-w-0 flex-1 space-y-3 rounded-2xl rounded-tl-sm border bg-card px-4 py-3.5 shadow-xs",
        grounding?.status === "suppressed" && "border-warning-border")}>
        <p className="text-xs font-medium text-muted-foreground">
          {withheld ? grounding?.status === "abstained" ? "No answer in the published documents" : "Answer withheld" : "AI-generated answer"}
        </p>
        <p className="text-[0.9375rem] leading-relaxed whitespace-pre-wrap">{reply.trim() ? reply : "The model returned no answer text."}</p>
        {(meta.finish_reason === "length" || meta.finish_reason === "max_tokens") && (
          <Notice tone="warning" title="This answer may be cut short">
            <p>It reached the configured output limit.</p>
          </Notice>
        )}
        {grounding && grounding.sources.length > 0 && <SourceList title="Sources" sources={grounding.sources} testId="reply-sources" />}
        {grounding && grounding.related_sections.length > 0 && (
          <SourceList title="Relevant policy sections" sources={grounding.related_sections} testId="reply-related" />
        )}
        <div className="border-t pt-3">
          <TechnicalDetails traceId={meta.trace_id} testId="reply-trace-id">
            <dl className="grid w-full grid-cols-[auto_1fr] gap-x-4 gap-y-1 sm:grid-cols-[auto_1fr_auto_1fr]">
              <dt>Prompt</dt>
              <dd data-testid="reply-prompt" className="text-foreground">{meta.prompt.key} v{meta.prompt.version}</dd>
              <dt>Model</dt>
              <dd data-testid="reply-model" className="text-foreground">{meta.model ?? "Not called"}</dd>
              <dt>Latency</dt>
              <dd data-testid="reply-latency" className="text-foreground">{formatLatency(meta.latency_ms)}</dd>
              <dt>Tokens</dt>
              <dd data-testid="reply-tokens" className="text-foreground">
                {meta.usage.input_tokens ?? "?"} in / {meta.usage.output_tokens ?? "?"} out
              </dd>
              {grounding && (
                <>
                  <dt>Knowledge</dt>
                  <dd data-testid="reply-knowledge" className="text-foreground">Revision {grounding.knowledge_revision}</dd>
                  <dt>Grounding</dt>
                  <dd data-testid="reply-grounding" className="text-foreground">{groundingNames[grounding.status]}</dd>
                </>
              )}
            </dl>
          </TechnicalDetails>
        </div>
      </div>
    </article>
  );
}
