import { ArrowLeft, CircleAlert, CircleCheck, Clock3, ExternalLink, Gauge, Info, RefreshCw, TriangleAlert } from "lucide-react";
import { useCallback, useState, type KeyboardEvent, type ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { StatusPill } from "@/components/ui/status-pill";
import { AdminApiError, adminApi, type CurrentUser, type TraceDetail } from "@/features/admin/api";
import type { KnowledgeChunkDetail, TraceExecution, TraceFinding, TraceKnowledge, TraceSpan } from "@/features/admin/contracts";
import { revisionQuery } from "@/features/admin/revision-selection";
import {
  attributeText, categoryLabels, explainError, formatDuration, formatMoment, normalizeReferenceId,
  operationName, resultsPath, sourceLabels,
} from "@/features/admin/trace-format";
import { Breakable, OutcomeBadge, SourceBadge } from "@/features/admin/TracesPage";
import { Facts, Loading, PageHeader, Problem } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const indents = ["pl-0", "pl-4", "pl-8", "pl-12", "pl-16", "pl-20", "pl-24", "pl-28"] as const;
const kindLabels: Record<TraceSpan["kind"], string> = {
  server: "Incoming request", client: "Outgoing call", internal: "Internal step",
  producer: "Message sent", consumer: "Message received", unspecified: "Operation",
};
const statusLabels: Record<TraceSpan["status"], string> = { error: "Failed", ok: "Succeeded", unset: "Completed" };
const rowColumns = "grid-cols-[minmax(11rem,2fr)_minmax(9rem,3fr)_4.5rem]";

function BackLink() {
  return (
    <Button variant="ghost" size="sm" className="-ml-2 w-fit" asChild>
      <a href={resultsPath()}><ArrowLeft aria-hidden="true" /> Back to results</a>
    </Button>
  );
}

const optionalMs = (value: number | null | undefined) => value === null || value === undefined ? "Not reported" : formatDuration(value);
const suppressionReasons: Record<string, string> = {
  unsupported_figure: "it stated figures not found in its sources",
  insufficient_support: "most statements were not supported by its sources",
  action_claim: "it claimed to have performed an action",
  credential_request: "it asked for a credential",
};
const groundingText: Record<NonNullable<TraceKnowledge["grounding"]>, string> = {
  verified: "Supported by sources", partially_verified: "Partly supported", unverified: "Not verified",
  abstained: "Not covered (no model call)", suppressed: "Answer withheld",
};

function KnowledgeUsed({ knowledge, user }: { knowledge: TraceKnowledge; user: CurrentUser }) {
  const canRead = user.permissions.includes("knowledge:read");
  const load = useCallback(async () => {
    if (!canRead) return { baseKey: null, chunks: new Map<string, KnowledgeChunkDetail>() };
    const bases = await adminApi.knowledgeBases();
    const ids = [...new Set([...knowledge.chunk_ids, ...knowledge.cited_chunk_ids])].slice(0, 16);
    const resolved = await Promise.all(ids.map((id) => adminApi.knowledgeChunk(id).then((chunk) => chunk, () => null)));
    return {
      baseKey: bases.find((base) => base.id === knowledge.base_id)?.key ?? null,
      chunks: new Map(resolved.filter((chunk): chunk is KnowledgeChunkDetail => chunk !== null).map((chunk) => [chunk.id, chunk])),
    };
  }, [canRead, knowledge]);
  const { remote } = useRemote(load);
  const names = remote.state === "ready" ? remote.data : null;
  const cited = new Set(knowledge.cited_chunk_ids);
  return (
    <section className="space-y-2 border-t pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Knowledge</h3>
        {names?.baseKey && knowledge.revision !== null && (
          <Button variant="outline" size="sm" asChild>
            <a href={`/admin/knowledge/${encodeURIComponent(names.baseKey)}?revision=${knowledge.revision}`}>Open knowledge revision <ExternalLink aria-hidden="true" /></a>
          </Button>
        )}
      </div>
      <p className="text-sm">
        Revision {knowledge.revision ?? "?"} · {knowledge.revision_state === "unpublished" ? "unpublished (Playground test)" : "published"} ·{" "}
        {knowledge.strategy === "retrieval" ? `${knowledge.retrieval_mode === "dense" ? "semantic" : "hybrid"} retrieval` : "full document context"}
      </p>
      {knowledge.revision_id && <p className="text-xs text-muted-foreground">Revision ID <code className="break-all">{knowledge.revision_id}</code></p>}
      <Facts columns={3} items={[
        ["Grounding", knowledge.grounding ? groundingText[knowledge.grounding] : "Not recorded"],
        ["Supported statements", knowledge.sentences === null ? "Not recorded" : `${knowledge.supported_sentences ?? 0} of ${knowledge.sentences}`],
        ["Citations", `${knowledge.citations_verified ?? 0} verified · ${knowledge.citations_matched ?? 0} matched · ${knowledge.citations_invalid ?? 0} invalid`],
        ["Best similarity", knowledge.best_similarity === null ? "Not recorded" : `${knowledge.best_similarity}${knowledge.min_similarity === null ? "" : ` (threshold ${knowledge.min_similarity})`}`],
        ["Context", `${optional(knowledge.estimated_input_tokens)} estimated tokens of ${optional(knowledge.context_window)}`],
        ["Superseded sections", knowledge.superseded === null ? "Not recorded" : knowledge.superseded === 0 ? "None" : `${knowledge.superseded} excluded (a higher-precedence document has the same section)`],
        ["Embedding", `${optional(knowledge.embedding_model)} · ${optional(knowledge.embedding_input_tokens)} tokens`],
      ]} />
      {knowledge.chunk_ids.length > 0 && (
        <ol className="space-y-1 text-sm" aria-label="Retrieved sections">
          {knowledge.chunk_ids.map((chunkId, index) => {
            const chunk = names?.chunks.get(chunkId);
            return (
              <li key={chunkId} className="flex flex-wrap items-baseline justify-between gap-x-3 rounded-md border px-3 py-1.5">
                <span className="min-w-0">
                  <span className="font-medium">{index + 1}. {chunk ? `${chunk.document_title} v${chunk.document_version}` : "Section"}</span>
                  <span className="text-muted-foreground"> · {chunk ? chunk.section_path.split(" > ").slice(-1)[0] : <code className="text-xs">{chunkId}</code>}</span>
                </span>
                <span className="flex items-center gap-2 text-xs text-muted-foreground">
                  {knowledge.similarities[index] !== undefined && `similarity ${knowledge.similarities[index]}`}
                  {cited.has(chunkId) && <StatusPill tone="success">Cited</StatusPill>}
                </span>
              </li>
            );
          })}
        </ol>
      )}
      {!canRead && <p className="text-xs text-muted-foreground">Document names are shown to accounts that can read the knowledge base. Identifiers only are recorded in traces.</p>}
    </section>
  );
}
const optional = (value: string | number | null, suffix = "") => value === null ? "Not reported" : `${value}${suffix}`;

function Completeness({ detail, refresh }: { detail: TraceDetail; refresh: () => void }) {
  const incomplete = detail.findings.find(({ kind }) => kind === "incomplete");
  if (detail.summary.complete && !detail.truncated) return null;
  const arriving = incomplete?.recent === true;
  return (
    <Alert className="border-warning-border bg-warning-soft text-warning" role="status">
      <TriangleAlert aria-hidden="true" />
      <AlertTitle>{arriving ? "This trace is still arriving" : "This trace is incomplete"}</AlertTitle>
      <AlertDescription className="text-warning">
        {incomplete && (arriving
          ? <p>Some operations have not been exported yet. Spans are sent in batches, so a recent execution can take a few seconds to appear in full.</p>
          : <p>Some operations are missing from the trace store. They may never have been exported, or part of the trace may have expired. Timings cover only the operations that were stored.</p>)}
        {detail.truncated && <p>This trace has more operations than can be shown. The first 1,000 are listed.</p>}
        <Button variant="outline" size="sm" onClick={refresh}><RefreshCw aria-hidden="true" /> Refresh trace</Button>
      </AlertDescription>
    </Alert>
  );
}

function WhatHappened({ detail, spans, show }: {
  detail: TraceDetail; spans: Map<string, TraceSpan>; show: (spanId: string) => void;
}) {
  const { summary, execution, findings } = detail;
  const find = (kind: TraceFinding["kind"]) => findings.find((finding) => finding.kind === kind);
  const failure = find("failure");
  const recovered = find("recovered");
  const bottleneck = find("bottleneck");
  const coldStart = find("cold_start");
  const statements: { key: string; icon: ReactNode; text: string; spanId?: string | null }[] = [];

  if (failure) {
    const span = failure.span_id ? spans.get(failure.span_id) : undefined;
    const timeout = failure.error_code === "ai_backend_timeout" && execution?.configuration.timeout_seconds
      ? ` The configured timeout was ${execution.configuration.timeout_seconds} s.` : "";
    statements.push({
      key: "failure", spanId: failure.span_id,
      icon: <CircleAlert className="size-4 text-destructive" aria-hidden="true" />,
      text: `${span ? categoryLabels[span.category] : "An operation"} failed. ${
        failure.error_code === null && summary.http_status !== null && summary.http_status >= 400
          ? `The request returned HTTP ${summary.http_status}.` : explainError(failure.error_code)
      }${timeout}`,
    });
  } else if (summary.outcome === "succeeded") {
    statements.push({
      key: "success", icon: <CircleCheck className="size-4 text-success" aria-hidden="true" />,
      text: `The ${execution ? "execution" : "request"} completed successfully${summary.http_status === null ? "" : ` and returned HTTP ${summary.http_status}`}.`,
    });
  } else if (summary.outcome === "unknown") {
    statements.push({
      key: "unknown", icon: <Info className="size-4 text-primary" aria-hidden="true" />,
      text: "The stored spans do not establish a final outcome.",
    });
  }
  if (recovered) {
    statements.push({
      key: "recovered", spanId: recovered.span_id, icon: <TriangleAlert className="size-4 text-warning" aria-hidden="true" />,
      text: "One or more operations reported errors, but the request still succeeded.",
    });
  }
  if (find("not_an_execution")) {
    statements.push({
      key: "other", icon: <Info className="size-4 text-primary" aria-hidden="true" />,
      text: "There is no assistant or playground execution in the stored spans.",
    });
  }
  if (bottleneck?.span_id && bottleneck.duration_ms !== null) {
    const span = spans.get(bottleneck.span_id);
    statements.push({
      key: "bottleneck", spanId: bottleneck.span_id,
      icon: <Gauge className="size-4 text-warning" aria-hidden="true" />,
      text: `Most time was spent in ${span ? `${categoryLabels[span.category].toLowerCase()} (${operationName(span)})` : "one operation"}: ${formatDuration(bottleneck.duration_ms)} of its own time, ${Math.round((bottleneck.share ?? 0) * 100)}% of the whole trace.`,
    });
  }
  if (execution && execution.timings.generation_ms !== null && execution.response.output_tokens !== null) {
    const { timings, response } = execution;
    statements.push({
      key: "generation", icon: <Clock3 className="size-4 text-primary" aria-hidden="true" />,
      text: `The model read ${optional(response.input_tokens)} prompt tokens in ${optionalMs(timings.prompt_evaluation_ms)} and generated ${response.output_tokens} tokens in ${formatDuration(timings.generation_ms ?? 0)}.`,
    });
  }
  if (coldStart && coldStart.duration_ms !== null) {
    statements.push({
      key: "cold", spanId: coldStart.span_id,
      icon: <TriangleAlert className="size-4 text-warning" aria-hidden="true" />,
      text: `The model needed ${formatDuration(coldStart.duration_ms)} to load into memory before answering. A longer keep-alive keeps the model loaded between requests.`,
    });
  }
  const knowledge = execution?.knowledge;
  if (knowledge) {
    const retrieved = knowledge.strategy === "retrieval"
      ? `retrieved ${knowledge.returned ?? 0} section${knowledge.returned === 1 ? "" : "s"} from knowledge revision ${knowledge.revision ?? "?"}`
      : `included ${knowledge.returned ?? "all"} sections of knowledge revision ${knowledge.revision ?? "?"}`;
    statements.push({
      key: "knowledge", icon: <Info className="size-4 text-primary" aria-hidden="true" />,
      text: `The engine ${retrieved}${knowledge.revision_state === "unpublished" ? " (an unpublished revision, tested in the Playground)" : ""}${execution.timings.retrieval_ms ? ` in ${formatDuration(execution.timings.retrieval_ms)}` : ""}.`,
    });
  }
  const abstained = find("abstained");
  if (abstained) {
    statements.push({
      key: "abstained", spanId: abstained.span_id, icon: <Info className="size-4 text-primary" aria-hidden="true" />,
      text: "No published section was relevant enough, so the assistant said the documents do not cover the question and the model was not called.",
    });
  }
  const suppressed = find("suppressed");
  if (suppressed) {
    statements.push({
      key: "suppressed", spanId: suppressed.span_id, icon: <TriangleAlert className="size-4 text-warning" aria-hidden="true" />,
      text: `The model's answer was withheld: ${(suppressed.reasons ?? []).map((reason) => suppressionReasons[reason] ?? reason).join("; ") || "it was not supported by its sources"}.`,
    });
  }
  const invalid = find("invalid_citations");
  if (invalid?.count) {
    statements.push({
      key: "invalid", icon: <TriangleAlert className="size-4 text-warning" aria-hidden="true" />,
      text: `The model cited ${invalid.count} source label${invalid.count === 1 ? "" : "s"} that it was not given; they were not shown as sources.`,
    });
  }

  return (
    <Card className={cn("border-l-4", failure ? "border-l-destructive" : summary.outcome === "succeeded" ? "border-l-success" : "border-l-warning")}>
      <CardContent>
        <h2 className="mb-3 text-lg font-semibold">What happened</h2>
        <ul className="space-y-3">
          {statements.map(({ key, icon, text, spanId }) => (
            <li key={key} className="flex gap-3 text-sm leading-6">
              <span className="mt-1 shrink-0">{icon}</span>
              <div className="min-w-0">
                <p>{text}</p>
                {spanId && spans.has(spanId) &&
                  <Button variant="link" size="sm" className="h-auto px-0" onClick={() => show(spanId)}>Show operation</Button>}
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

function VersionsUsed({ execution, user }: { execution: TraceExecution; user: CurrentUser }) {
  const { prompt, configuration } = execution;
  const canReadPrompts = user.permissions.includes("prompts:read");
  const canReadConfig = user.permissions.includes("config:read");
  return (
    <Card>
      <CardContent className="space-y-4">
        <h2 className="text-lg font-semibold">Versions used</h2>
        <section className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Prompt</h3>
            {canReadPrompts && prompt && prompt.version !== null && prompt.version_id && (
              <Button variant="outline" size="sm" asChild>
                <a href={`/admin/prompts/${encodeURIComponent(prompt.key)}${revisionQuery(prompt.version, prompt.version_id)}`}>
                  Open prompt history <ExternalLink aria-hidden="true" />
                </a>
              </Button>
            )}
          </div>
          {prompt ? (
            <p className="text-sm">
              <code className="break-all">{prompt.key}</code>
              {prompt.version === null
                ? <span className="text-muted-foreground"> · The execution failed before a prompt version was selected.</span>
                : <> · Version {prompt.version}</>}
            </p>
          ) : <p className="text-sm text-muted-foreground">No prompt was recorded.</p>}
          {prompt?.version_id && <p className="text-xs text-muted-foreground">Version ID <code className="break-all">{prompt.version_id}</code></p>}
          {prompt && prompt.version !== null && !prompt.version_id && <p className="text-xs text-muted-foreground">This trace did not record a prompt revision ID. The registry match cannot be verified.</p>}
        </section>
        <section className="space-y-2 border-t pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Runtime configuration</h3>
            {canReadConfig && configuration.version !== null && configuration.version_id && (
              <Button variant="outline" size="sm" asChild>
                <a href={`/admin/configuration${revisionQuery(configuration.version, configuration.version_id)}`}>
                  Open configuration history <ExternalLink aria-hidden="true" />
                </a>
              </Button>
            )}
          </div>
          {configuration.version !== null && !configuration.version_id && <p className="text-xs text-muted-foreground">This trace did not record a configuration revision ID. The registry match cannot be verified.</p>}
          {configuration.version === null
            ? <p className="text-sm text-muted-foreground">The execution failed before the runtime configuration was applied.</p>
            : <Facts columns={3} items={[
              ["Configuration version", `Version ${configuration.version}`],
              ["Provider", configuration.provider === "bedrock" ? "Amazon Bedrock" : configuration.provider === "ollama" ? "Ollama" : "Not recorded"],
              ["Model", optional(configuration.model)],
              ["Temperature", optional(configuration.temperature)],
              ["Maximum output tokens", optional(configuration.max_output_tokens)],
              ["Request timeout", optional(configuration.timeout_seconds, " s")],
              ...(configuration.provider === "bedrock" ? [] : [[
                "Keep-alive", configuration.keep_alive === "-1" ? "Indefinite" : optional(configuration.keep_alive),
              ] as const]),
            ]} />}
        </section>
        {execution.knowledge && <KnowledgeUsed knowledge={execution.knowledge} user={user} />}
        {execution.history_messages !== null && (
          <p className="border-t pt-3 text-sm text-muted-foreground">
            {execution.history_messages === 0 ? "No earlier conversation messages were included."
              : `${execution.history_messages} earlier conversation messages were included.`}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

/** Moves focus between operation rows with the arrow keys. Selecting still needs Enter or Space. */
function moveFocus(event: KeyboardEvent<HTMLOListElement>) {
  const keys = ["ArrowDown", "ArrowUp", "Home", "End"];
  if (!keys.includes(event.key)) return;
  const rows = [...event.currentTarget.querySelectorAll<HTMLButtonElement>("button")];
  const current = rows.indexOf(document.activeElement as HTMLButtonElement);
  if (current < 0) return;
  event.preventDefault();
  const next = event.key === "Home" ? 0 : event.key === "End" ? rows.length - 1
    : Math.min(rows.length - 1, Math.max(0, current + (event.key === "ArrowDown" ? 1 : -1)));
  rows[next]?.focus();
}

function Waterfall({ spans, selectedId, flagged, select }: {
  spans: TraceSpan[]; selectedId: string | undefined; flagged: Set<string>; select: (spanId: string) => void;
}) {
  const total = Math.max(0.001, ...spans.map((span) => span.start_offset_ms + span.duration_ms));
  return (
    <Card className="min-w-0 gap-0">
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold">Operations</h2>
          <p className="text-xs text-muted-foreground">Nested by caller, in start order. Bars use the recorded start and duration of each operation. Use the arrow keys to move between rows.</p>
        </div>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Operations waterfall">
          <div className="min-w-[36rem]">
            <div className={cn("grid gap-3 border-b pb-2 text-xs text-muted-foreground", rowColumns)}>
              <span>Operation</span>
              <span className="flex justify-between tabular-nums" aria-hidden="true">
                {[0, 0.25, 0.5, 0.75, 1].map((fraction) => <span key={fraction}>{formatDuration(total * fraction)}</span>)}
              </span>
              <span className="text-right">Duration</span>
            </div>
            <ol aria-label="Operations in this trace" onKeyDown={moveFocus}>
              {spans.map((span) => {
                const left = Math.min(999, (span.start_offset_ms / total) * 1000);
                const width = Math.max(4, Math.min(1000 - left, (span.duration_ms / total) * 1000));
                const failed = span.status === "error";
                return (
                  <li key={span.span_id}>
                    <button id={`span-${span.span_id}`} type="button" aria-pressed={span.span_id === selectedId} onClick={() => select(span.span_id)}
                      className={cn("relative grid w-full items-center gap-3 rounded-md px-1 py-1.5 text-left transition-colors duration-150 before:absolute before:inset-y-1 before:left-0 before:w-0.5 before:rounded-full before:bg-primary before:opacity-0 before:transition-opacity before:duration-150 hover:bg-muted aria-pressed:bg-secondary aria-pressed:before:opacity-100", rowColumns)}>
                      <span className={cn("flex min-w-0 items-center gap-2", indents[Math.min(span.depth, indents.length - 1)])}>
                        {failed ? <CircleAlert className="size-4 shrink-0 text-destructive" aria-label="Failed" />
                          : flagged.has(span.span_id) ? <Gauge className="size-4 shrink-0 text-warning" aria-label="Slowest operation" />
                            : <span className="size-4 shrink-0" aria-hidden="true" />}
                        <span className="min-w-0">
                          <span className={cn("block truncate text-sm font-medium", failed && "text-destructive")}>{categoryLabels[span.category]}</span>
                          <span className="block truncate font-mono text-xs text-muted-foreground">{operationName(span)}</span>
                          {span.orphan && <span className="block text-xs text-warning">Parent operation missing</span>}
                        </span>
                      </span>
                      <svg className="h-5 w-full" viewBox="0 0 1000 20" preserveAspectRatio="none" aria-hidden="true">
                        {[0, 250, 500, 750, 1000].map((x) => <line key={x} x1={x} x2={x} y1="0" y2="20" className="stroke-border" strokeWidth="1" vectorEffect="non-scaling-stroke" />)}
                        <rect x="0" y="9" width="1000" height="2" className="fill-muted" />
                        <rect x={left} y="3" width={width} height="14" rx="2"
                          className={failed ? "fill-destructive" : flagged.has(span.span_id) ? "fill-warning" : "fill-primary/70"} />
                      </svg>
                      <span className="text-right text-xs tabular-nums">{formatDuration(span.duration_ms)}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function SpanDetails({ span }: { span: TraceSpan | undefined }) {
  if (!span) return null;
  const failed = span.status === "error";
  return (
    <Card tabIndex={0} role="region" aria-label="Selected operation details"
      className="min-w-0 xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:overflow-y-auto">
      <CardContent className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold">Selected operation</h2>
          <p className="mt-2 font-medium">{categoryLabels[span.category]}</p>
          <p className="font-mono text-xs break-all text-muted-foreground">{operationName(span)}</p>
        </div>
        <div className={cn("rounded-md border p-3 text-sm", failed ? "border-danger-border bg-danger-soft text-destructive" : "bg-muted")}>
          <p className="font-medium">{statusLabels[span.status]}{span.error_code && <> · <code><Breakable text={span.error_code} /></code></>}</p>
          {failed && <p className="mt-1">{explainError(span.error_code)}</p>}
        </div>
        <Facts items={[
          ["Started after", formatDuration(span.start_offset_ms)],
          ["Duration", formatDuration(span.duration_ms)],
          ["Own time", formatDuration(span.self_time_ms)],
          ["Type", kindLabels[span.kind]],
        ]} />
        <section>
          <h3 className="mb-2 text-sm font-semibold">Recorded metadata</h3>
          {span.attributes.length ? (
            <dl className="divide-y rounded-md border text-sm">
              {span.attributes.map(({ key, value }) => (
                <div key={key} className="grid gap-1 px-3 py-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
                  <dt className="font-mono text-xs break-all text-muted-foreground">{key}</dt>
                  <dd className="break-all">{attributeText(value)}</dd>
                </div>
              ))}
            </dl>
          ) : <p className="text-sm text-muted-foreground">No metadata was recorded for this operation.</p>}
          <p className="mt-2 text-xs text-muted-foreground">
            Only approved execution metadata is shown. Messages, prompt text, SQL statements and full addresses are never displayed.
          </p>
        </section>
      </CardContent>
    </Card>
  );
}

function Timings({ execution }: { execution: TraceExecution }) {
  const { timings, response } = execution;
  return (
    <Card>
      <CardContent className="space-y-3">
        <h2 className="text-lg font-semibold">Timing and response</h2>
        <Facts columns={3} items={[
          ["Total execution", formatDuration(timings.total_ms)],
          ["Model call", optionalMs(timings.model_call_ms)],
          ["Model load", optionalMs(timings.model_load_ms)],
          ["Prompt evaluation", optionalMs(timings.prompt_evaluation_ms)],
          ["Generation", optionalMs(timings.generation_ms)],
          ["Application overhead", optionalMs(timings.engine_overhead_ms)],
          ...(execution.knowledge ? [
            ["Knowledge retrieval", optionalMs(timings.retrieval_ms)] as const,
            ["Embeddings (local)", optionalMs(timings.embedding_ms)] as const,
            ["Groundedness check", optionalMs(timings.grounding_ms)] as const,
          ] : []),
          ["Response model", optional(response.model)],
          ["Finish reason", optional(response.finish_reason)],
          ["Input tokens", optional(response.input_tokens)],
          ["Output tokens", optional(response.output_tokens)],
        ]} />
      </CardContent>
    </Card>
  );
}

function TraceView({ detail, user, refresh }: { detail: TraceDetail; user: CurrentUser; refresh: () => void }) {
  const { summary, execution, spans, findings, service } = detail;
  const byId = new Map(spans.map((span) => [span.span_id, span]));
  const failure = findings.find(({ kind }) => kind === "failure")?.span_id ?? undefined;
  const bottleneck = findings.find(({ kind }) => kind === "bottleneck")?.span_id ?? undefined;
  const [selectedId, select] = useState(failure ?? bottleneck ?? spans[0]?.span_id);
  const flagged = new Set(bottleneck ? [bottleneck] : []);

  function show(spanId: string) {
    select(spanId);
    document.getElementById(`span-${spanId}`)?.focus();
  }

  const title = !execution
    ? summary.outcome === "failed" ? "Failed request" : summary.outcome === "succeeded" ? "Successful request" : "Trace"
    : summary.outcome === "failed" ? "Failed execution" : summary.outcome === "succeeded" ? "Successful execution" : "Execution outcome unknown";
  return (
    <>
      <BackLink />
      <PageHeader section="Observability" title={title}
        description={`${summary.source ? sourceLabels[summary.source] : "Unknown source"} · started ${formatMoment(summary.started_at)}`}
        actions={<Button variant="outline" onClick={refresh}><RefreshCw aria-hidden="true" /> Refresh</Button>} />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <OutcomeBadge outcome={summary.outcome} />
        {summary.error_code && <code className="text-xs"><Breakable text={summary.error_code} /></code>}
        <SourceBadge source={summary.source} />
        <StatusPill tone={summary.complete ? "success" : "warning"}>{summary.complete ? "Complete stored trace" : "Partial trace"}</StatusPill>
        <span className="text-xs font-medium text-muted-foreground">Reference ID</span>
        <code className="rounded bg-muted px-1.5 py-0.5 text-xs break-all select-all">{summary.trace_id}</code>
        <CopyButton value={summary.trace_id} />
      </div>
      <Completeness detail={detail} refresh={refresh} />
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
        <WhatHappened detail={detail} spans={byId} show={show} />
        {execution && <VersionsUsed execution={execution} user={user} />}
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {([
          ["Execution time", formatDuration(summary.duration_ms)],
          ["HTTP status", optional(summary.http_status)],
          ["Model", optional(summary.model)],
          ["Operations", summary.span_count],
        ] as [string, ReactNode][]).map(([label, value]) => (
          <div key={label} className="min-w-0 rounded-xl border bg-card px-4 py-2.5">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="mt-0.5 text-sm font-semibold break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(18rem,1fr)]">
        <Waterfall spans={spans} selectedId={selectedId} flagged={flagged} select={select} />
        <SpanDetails span={selectedId ? byId.get(selectedId) : undefined} />
      </div>
      {execution && <Timings execution={execution} />}
      <p className="text-xs text-muted-foreground">
        Recorded by {service.name ?? "an unknown service"}{service.version && ` ${service.version}`}
        {service.environment && ` in the ${service.environment} environment`}.
      </p>
    </>
  );
}

function TraceLoader({ traceId, user }: { traceId: string; user: CurrentUser }) {
  const load = useCallback(() => adminApi.trace(traceId), [traceId]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <><BackLink /><Loading label="Loading trace…" /></>;
  if (remote.state === "error") {
    const notFound = remote.error instanceof AdminApiError && remote.error.code === "trace_not_found";
    return (
      <>
        <BackLink />
        <PageHeader section="Observability" title={notFound ? "Trace not found" : "Trace unavailable"}
          description={`Reference ID ${traceId}`} />
        {notFound && remote.error instanceof AdminApiError ? (
          <Alert role="status">
            <Info aria-hidden="true" />
            <AlertTitle>No trace data yet</AlertTitle>
            <AlertDescription>
              <p>{remote.error.message}</p>
              <Button variant="outline" size="sm" onClick={retry}><RefreshCw aria-hidden="true" /> Try again</Button>
            </AlertDescription>
          </Alert>
        ) : <Problem error={remote.error} retry={retry} />}
      </>
    );
  }
  return <TraceView key={remote.data.spans.length} detail={remote.data} user={user} refresh={retry} />;
}

export function TraceDetailPage({ traceId, user }: { traceId: string; user: CurrentUser }) {
  const normalized = normalizeReferenceId(traceId);
  if (normalized === null) {
    return (
      <>
        <BackLink />
        <PageHeader section="Observability" title="Reference ID not recognised"
          description="A reference ID has 32 characters, using the digits 0 to 9 and the letters a to f." />
      </>
    );
  }
  return <TraceLoader traceId={normalized} user={user} />;
}
