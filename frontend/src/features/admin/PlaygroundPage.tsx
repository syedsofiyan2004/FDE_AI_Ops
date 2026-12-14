import { Activity, CircleAlert, FlaskConical, Play } from "lucide-react";
import { useCallback, useState, type FormEvent, type ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill, type Tone } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import { AdminApiError, adminApi, type PlaygroundResult, type PromptSummary, type Version } from "@/features/admin/api";
import type { GroundingStatus, PlaygroundKnowledge } from "@/features/admin/contracts";
import { formatSetting } from "@/features/admin/runtime-format";
import { RuntimeSettingsSummary } from "@/features/admin/RuntimeSettingsSummary";
import { tracePath } from "@/features/admin/trace-format";
import { Facts, Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { formatModelReply } from "@/lib/model-reply";

const MAX_MESSAGE = 2000;
const versionTone: Record<Version["status"], Tone> = { active: "success", draft: "warning", archived: "neutral" };
const versionNoun: Record<Version["status"], string> = { active: "Active version", draft: "Draft", archived: "Archived version" };

interface LinkRequest { promptKey: string; version: number | null; knowledge: string; knowledgeRevision: number | null }

const groundingTone: Record<GroundingStatus, Tone> = {
  verified: "success", partially_verified: "warning", unverified: "warning", abstained: "info", suppressed: "danger",
};
const groundingLabel: Record<GroundingStatus, string> = {
  verified: "Supported by sources", partially_verified: "Partly supported", unverified: "Not verified",
  abstained: "Not covered by the documents", suppressed: "Answer withheld",
};
const reasonText: Record<string, string> = {
  unsupported_figure: "It stated figures that are not in the sources it was given.",
  insufficient_support: "Most of its statements are not supported by the sources.",
  action_claim: "It claimed to have performed an action.",
  credential_request: "It asked for a credential or code.",
  no_relevant_passage: "No section of the published documents was relevant enough to answer.",
};

/** A link can name a prompt and saved version, or a knowledge base and revision to test. Anything else is a manual choice. */
function readLinkRequest(): LinkRequest {
  const params = new URLSearchParams(window.location.search);
  const number = (name: string) => {
    const value = Number(params.get(name));
    return Number.isInteger(value) && value > 0 ? value : null;
  };
  const knowledge = params.get("knowledge") ?? "";
  return {
    promptKey: params.get("prompt") ?? "", version: number("version"),
    knowledge: /^[a-z0-9][a-z0-9-]*[a-z0-9]$/.test(knowledge) ? knowledge : "", knowledgeRevision: number("knowledgeRevision"),
  };
}

function GroundingPanel({ knowledge }: { knowledge: PlaygroundKnowledge }) {
  const cited = new Map(knowledge.citations.map((citation) => [citation.label, citation]));
  return (
    <section className="space-y-3 border-t pt-4" aria-label="Grounding">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Grounding</h3>
        <StatusPill tone={groundingTone[knowledge.status]}>{groundingLabel[knowledge.status]}</StatusPill>
      </div>
      <p className="text-xs text-muted-foreground">
        Knowledge base <code>{knowledge.knowledge.base_key}</code> · revision {knowledge.knowledge.revision} ({knowledge.knowledge.status.replace("_", " ")}) ·{" "}
        {knowledge.knowledge.strategy === "retrieval" ? `${knowledge.knowledge.retrieval_mode === "dense" ? "semantic" : "hybrid"} retrieval` : "full document context"}
      </p>
      {knowledge.reasons.length > 0 && (
        <ul className="list-disc space-y-0.5 pl-5 text-sm">{knowledge.reasons.map((reason) => <li key={reason}>{reasonText[reason] ?? reason}</li>)}</ul>
      )}
      {knowledge.withheld_reply && (
        <details className="rounded-md border border-danger-border bg-danger-soft p-3 text-sm">
          <summary className="w-fit cursor-pointer font-medium text-destructive">Withheld model reply (visible to administrators only)</summary>
          <p className="mt-2 whitespace-pre-wrap break-words">{formatModelReply(knowledge.withheld_reply)}</p>
          {knowledge.unsupported_figures.length > 0 && <p className="mt-2 text-xs">Figures not found in its sources: {knowledge.unsupported_figures.join(", ")}</p>}
        </details>
      )}
      <Facts columns={3} items={[
        ["Supported statements", `${knowledge.supported_sentences} of ${knowledge.sentences}`],
        ["Best similarity", knowledge.best_similarity === null ? "—" : `${knowledge.best_similarity}${knowledge.min_similarity === null ? "" : ` (needs ${knowledge.min_similarity})`}`],
        ["Context sent", `${knowledge.context_chars.toLocaleString()} characters${knowledge.dropped_for_budget ? `, ${knowledge.dropped_for_budget} dropped for budget` : ""}`],
      ]} />
      {knowledge.invalid_labels.length > 0 && (
        <p className="text-sm text-destructive">Invalid citation labels (no such source was supplied): {knowledge.invalid_labels.join(", ")}</p>
      )}
      {knowledge.passages.length > 0 ? (
        <ol className="space-y-2" aria-label="Sources supplied to the model">
          {knowledge.passages.map((passage) => {
            const citation = cited.get(passage.label);
            return (
              <li key={passage.chunk_id} className="rounded-md border p-3 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-medium"><code>[{passage.label}]</code> {passage.document_title} v{passage.document_version}</p>
                  <span className="flex flex-wrap gap-1">
                    {citation && <StatusPill tone={citation.supported ? "success" : "warning"}>
                      {citation.origin === "model" ? (citation.supported ? "Cited and supported" : "Cited, not supported") : "Matched source"}
                    </StatusPill>}
                    {passage.similarity !== null && <StatusPill>similarity {passage.similarity}</StatusPill>}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">{passage.section} · effective {passage.effective_from}
                  {passage.dense_rank !== null && ` · semantic rank ${passage.dense_rank}`}{passage.lexical_rank !== null && ` · keyword rank ${passage.lexical_rank}`}</p>
                <details className="mt-1 text-xs">
                  <summary className="w-fit cursor-pointer text-muted-foreground">Excerpt and identifiers</summary>
                  <p className="mt-1 text-sm whitespace-pre-wrap break-words">{passage.excerpt}</p>
                  <p className="mt-1 break-all text-muted-foreground">Chunk <code>{passage.chunk_id}</code> · SHA-256 <code>{passage.content_sha256}</code></p>
                </details>
              </li>
            );
          })}
        </ol>
      ) : <p className="text-sm text-muted-foreground">No sources were supplied to the model.</p>}
    </section>
  );
}

function KnowledgeRevisionSelect({ baseKey, value, onChange, disabled }: {
  baseKey: string; value: string; onChange: (value: string) => void; disabled: boolean;
}) {
  const load = useCallback(() => adminApi.revisions(baseKey), [baseKey]);
  const { remote } = useRemote(load);
  const revisions = remote.state === "ready" ? remote.data.filter((entry) => entry.document_count > 0) : [];
  const published = revisions.find((entry) => entry.status === "published");
  return (
    <div className="space-y-1.5">
      <Label htmlFor="playground-knowledge">Knowledge revision</Label>
      <select id="playground-knowledge" className={selectClass} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
        <option value="">{published ? `Published (revision ${published.version})` : "Published revision (none yet)"}</option>
        {revisions.map((entry) => (
          <option key={entry.id} value={entry.version}>Revision {entry.version} · {entry.status.replace("_", " ")}</option>
        ))}
      </select>
      <p className="text-xs text-muted-foreground">
        {remote.state === "error" ? "Revisions could not be listed; the published revision is used." : <>Test an unpublished revision without affecting the live assistant. <code>{baseKey}</code></>}
      </p>
    </div>
  );
}

function ActiveConfiguration() {
  const { remote, retry } = useRemote(adminApi.runtimeCurrent);
  return (
    <div className="rounded-md border bg-muted/60 p-3 text-sm">
      <p className="font-medium">Current runtime configuration</p>
      {remote.state === "loading" && <p className="mt-1 text-muted-foreground">Reading the active settings…</p>}
      {remote.state === "error" && (
        <p className="mt-1 text-muted-foreground">
          The active settings could not be read. The test still uses whatever is active when it runs.{" "}
          <Button variant="link" size="sm" className="h-auto p-0" type="button" onClick={retry}>Try again</Button>
        </p>
      )}
      {remote.state === "ready" && (
        <>
          <p className="mt-1 text-muted-foreground">
            v{remote.data.version} · {formatSetting("model", remote.data.settings)} · temperature {formatSetting("temperature", remote.data.settings)} ·
            up to {remote.data.settings.max_output_tokens} output tokens · {formatSetting("timeout_seconds", remote.data.settings)} timeout
          </p>
          <p className="mt-1.5 text-xs text-muted-foreground">
            A test uses these settings; it cannot override them. <a className="text-primary underline underline-offset-4" href="/admin/configuration">Review active runtime settings</a>
          </p>
        </>
      )}
    </div>
  );
}

function ReplyEmpty({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border border-dashed bg-card/60 p-6 text-sm text-muted-foreground">{children}</div>;
}

function RunResult({ result, canInspectTraces, selectedVersion }: {
  result: PlaygroundResult; canInspectTraces: boolean; selectedVersion: number | undefined;
}) {
  const { prompt, configuration, usage } = result;
  return (
    <Card>
      <CardContent className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold">Model reply</h2>
          <p className="mt-1 text-sm text-muted-foreground"><code>{prompt.key}</code> · Prompt v{prompt.version} · Configuration v{configuration.version}</p>
        </div>
        {selectedVersion !== undefined && selectedVersion !== prompt.version && (
          <Notice tone="info">
            <p>This is the result of an earlier run of prompt v{prompt.version}. Run again to test the version now selected.</p>
          </Notice>
        )}
        <p className="rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">{formatModelReply(result.reply) || "The model returned no text."}</p>
        {result.finish_reason === "length" && (
          <Notice tone="warning" title="The reply was cut off">
            <p>The model stopped at the maximum output length, so the reply may be incomplete. This is not an execution failure. An administrator can raise the output limit in the configuration settings.</p>
          </Notice>
        )}
        <Facts columns={3} items={[
          ["Prompt version", `v${prompt.version}`],
          ["Configuration", `v${configuration.version}`],
          ["Latency", `${result.latency_ms} ms`],
          ["Tokens (input / output)", `${usage.input_tokens ?? "—"} / ${usage.output_tokens ?? "—"}`],
          ["Finish reason", result.finish_reason ?? (result.model === null ? "No model call" : "Not reported")],
          ["Execution source", "Playground"],
          ...(result.knowledge ? [["Knowledge revision", `Revision ${result.knowledge.knowledge.revision}`] as const] : []),
        ]} />
        {result.knowledge && <GroundingPanel knowledge={result.knowledge} />}
        <details className="text-sm">
          <summary className="w-fit cursor-pointer rounded py-1 font-medium select-none">Settings used for this run</summary>
          <div className="mt-2"><RuntimeSettingsSummary settings={configuration.settings} columns={3} /></div>
        </details>
        <div className="space-y-2 border-t pt-4">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="text-xs font-medium text-muted-foreground">Reference ID</span>
            <code className="rounded bg-muted px-1.5 py-0.5 text-xs break-all select-all">{result.trace_id}</code>
            <CopyButton value={result.trace_id} />
          </div>
          {canInspectTraces && (
            <Button variant="outline" size="sm" asChild>
              <a href={tracePath(result.trace_id)}><Activity aria-hidden="true" /> Open trace</a>
            </Button>
          )}
          <p className="text-xs text-muted-foreground">A successful execution does not show the advice is correct. Nothing was published or saved.</p>
        </div>
      </CardContent>
    </Card>
  );
}

function Runner({ prompts, prompt, link, knowledgeLink, onPrompt, versions, canInspectTraces, canReadConfig, canUseKnowledge, refocus }: {
  prompts: PromptSummary[]; prompt: string; link: LinkRequest | null; knowledgeLink: LinkRequest; onPrompt: (key: string) => void;
  versions: Version[]; canInspectTraces: boolean; canReadConfig: boolean; canUseKnowledge: boolean; refocus: boolean;
}) {
  const requested = link?.version ?? null;
  const requestedMissing = requested !== null && !versions.some((entry) => entry.version === requested);
  const [version, select] = useState<number | undefined>(() => {
    if (requested !== null) return requestedMissing ? undefined : requested;
    return versions.find((entry) => entry.status === "active")?.version ?? versions[0]?.version;
  });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PlaygroundResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  const chosen = versions.find((entry) => entry.version === version);
  const boundBase = chosen?.knowledge?.base_key ?? "";
  const [knowledgeRevision, setKnowledgeRevision] = useState(
    () => knowledgeLink.knowledge && knowledgeLink.knowledgeRevision ? String(knowledgeLink.knowledgeRevision) : "",
  );
  const selectedRevision = boundBase && (boundBase === knowledgeLink.knowledge || !knowledgeLink.knowledge) && knowledgeRevision
    ? Number(knowledgeRevision) : null;
  const canReadKnowledge = canUseKnowledge && Boolean(boundBase);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || version === undefined || !message.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await adminApi.runPlayground(prompt, version, message.trim(), canReadKnowledge ? selectedRevision : null));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  const failureTrace = error instanceof AdminApiError ? error.traceId : null;
  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
      <Card>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-lg font-semibold"><FlaskConical className="size-5 text-primary" aria-hidden="true" /> Test setup</h2>
            {chosen && <StatusPill tone={versionTone[chosen.status]}>{versionNoun[chosen.status]} selected</StatusPill>}
          </div>
          <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
            <div className="space-y-1.5">
              <Label htmlFor="playground-prompt">Prompt</Label>
              <select id="playground-prompt" className={selectClass} value={prompt} disabled={busy || !prompts.length}
                autoFocus={refocus} onChange={(event) => onPrompt(event.target.value)}>
                <option value="">{prompts.length ? "Select a prompt" : "No prompts available"}</option>
                {prompts.map((item) => <option key={item.id} value={item.key}>{item.name}</option>)}
              </select>
            </div>
            {requestedMissing && (
              <Alert variant="destructive">
                <CircleAlert aria-hidden="true" />
                <AlertTitle>Version {requested} was not found</AlertTitle>
                <AlertDescription><p>The link named a version that is not saved for this prompt. Choose one of its saved versions below.</p></AlertDescription>
              </Alert>
            )}
            {prompt && (
              <div className="space-y-1.5">
                <Label htmlFor="playground-version">Prompt version</Label>
                <select id="playground-version" className={selectClass} value={version ?? ""} disabled={busy || versions.length === 0}
                  onChange={(event) => select(Number(event.target.value))}>
                  {!versions.length && <option value="">No saved versions</option>}
                  {versions.length > 0 && version === undefined && <option value="" disabled>Select a version</option>}
                  {versions.map((item) => <option key={item.id} value={item.version}>Version {item.version} · {item.status}{item.knowledge ? " · knowledge" : ""}</option>)}
                </select>
              </div>
            )}
            {knowledgeLink.knowledge && !boundBase && (
              <Notice tone="info"><p>To test knowledge base <code>{knowledgeLink.knowledge}</code>, choose a prompt version that answers from it.</p></Notice>
            )}
            {canReadKnowledge && (
              <KnowledgeRevisionSelect baseKey={boundBase} value={knowledgeRevision} disabled={busy} onChange={setKnowledgeRevision} />
            )}
            <div className="space-y-1.5">
              <Label htmlFor="playground-message">Test message</Label>
              <Textarea id="playground-message" className="min-h-28" maxLength={MAX_MESSAGE} required disabled={busy || !prompt}
                aria-describedby="playground-message-help" value={message} onChange={(event) => setMessage(event.target.value)} />
              <p id="playground-message-help" className="text-xs text-muted-foreground">
                {message.length}/{MAX_MESSAGE} characters. One message per run.
              </p>
            </div>
            {canReadConfig ? <ActiveConfiguration /> : (
              <p className="rounded-md border bg-muted/60 p-3 text-sm text-muted-foreground">The current runtime configuration is applied when the test runs.</p>
            )}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-muted-foreground">Testing does not publish or save anything.</p>
              <Button disabled={busy || version === undefined || !message.trim()}>
                <Play aria-hidden="true" /> {busy ? "Running…" : "Run test"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
      <div className="min-w-0 space-y-3" aria-live="polite">
        {busy && <Loading label="Waiting for the local model…" />}
        {!busy && error !== null && (
          <>
            <Problem error={error} />
            {canInspectTraces && failureTrace && (
              <Button variant="outline" size="sm" asChild>
                <a href={tracePath(failureTrace)}><Activity aria-hidden="true" /> Open trace</a>
              </Button>
            )}
          </>
        )}
        {!busy && result && <RunResult result={result} canInspectTraces={canInspectTraces} selectedVersion={version} />}
        {!busy && !result && error === null && (
          <ReplyEmpty>
            No test has been run yet. The reply, the exact prompt and configuration versions used, and the reference ID appear here.
          </ReplyEmpty>
        )}
      </div>
    </div>
  );
}

function Workbench({ prompts, prompt, link, knowledgeLink, onPrompt, canInspectTraces, canReadConfig, canUseKnowledge, refocus }: {
  prompts: PromptSummary[]; prompt: string; link: LinkRequest | null; knowledgeLink: LinkRequest; onPrompt: (key: string) => void;
  canInspectTraces: boolean; canReadConfig: boolean; canUseKnowledge: boolean; refocus: boolean;
}) {
  const load = useCallback(() => prompt ? adminApi.versions(prompt) : Promise.resolve<Version[]>([]), [prompt]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <Loading label="Loading prompt versions…" />;
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  return <Runner prompts={prompts} prompt={prompt} link={link} knowledgeLink={knowledgeLink} onPrompt={onPrompt} versions={remote.data}
    canInspectTraces={canInspectTraces} canReadConfig={canReadConfig} canUseKnowledge={canUseKnowledge} refocus={refocus} />;
}

export function PlaygroundPage({ canInspectTraces = false, canReadConfig = false, canUseKnowledge = false }: {
  canInspectTraces?: boolean; canReadConfig?: boolean; canUseKnowledge?: boolean;
}) {
  const { remote, retry } = useRemote(adminApi.prompts);
  const [link] = useState(readLinkRequest);
  const [prompt, setPrompt] = useState(link.promptKey);
  const [refocus, setRefocus] = useState(false);
  const known = remote.state === "ready" && remote.data.some((item) => item.key === prompt);
  const selectedPrompt = known ? prompt : "";
  const linkMissing = remote.state === "ready" && link.promptKey !== "" && !remote.data.some((item) => item.key === link.promptKey);
  return (
    <>
      <PageHeader section="Manage AI" title="Playground"
        description="Preview and validate a saved prompt version, including a draft, against the active runtime configuration. Each run is a genuine, traced execution and reports the exact versions used." />
      <Notice tone="info">
        <p>Testing never publishes a prompt or changes what the application uses, and the conversation is not saved.</p>
      </Notice>
      {remote.state === "loading" && <Loading label="Loading prompts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {linkMissing && prompt === link.promptKey && (
        <Alert variant="destructive">
          <CircleAlert aria-hidden="true" />
          <AlertTitle>Prompt “{link.promptKey}” was not found</AlertTitle>
          <AlertDescription><p>The link named a prompt that is not in the registry. Choose one below.</p></AlertDescription>
        </Alert>
      )}
      {remote.state === "ready" && (
        <Workbench key={selectedPrompt} prompts={remote.data} prompt={selectedPrompt}
          link={selectedPrompt !== "" && selectedPrompt === link.promptKey ? link : null} knowledgeLink={link}
          onPrompt={(key) => { setRefocus(true); setPrompt(key); }}
          canInspectTraces={canInspectTraces} canReadConfig={canReadConfig} canUseKnowledge={canUseKnowledge} refocus={refocus} />
      )}
    </>
  );
}
