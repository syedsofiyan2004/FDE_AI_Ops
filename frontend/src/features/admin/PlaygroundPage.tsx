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
import { formatSetting } from "@/features/admin/runtime-format";
import { RuntimeSettingsSummary } from "@/features/admin/RuntimeSettingsSummary";
import { tracePath } from "@/features/admin/trace-format";
import { Facts, Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { formatModelReply } from "@/lib/model-reply";

const MAX_MESSAGE = 2000;
const versionTone: Record<Version["status"], Tone> = { active: "success", draft: "warning", archived: "neutral" };
const versionNoun: Record<Version["status"], string> = { active: "Active version", draft: "Draft", archived: "Archived version" };

interface LinkRequest { promptKey: string; version: number | null }

/** A link from the Prompts page can name a prompt and a saved version. Anything else is a manual choice. */
function readLinkRequest(): LinkRequest {
  const params = new URLSearchParams(window.location.search);
  const version = Number(params.get("version"));
  return { promptKey: params.get("prompt") ?? "", version: Number.isInteger(version) && version > 0 ? version : null };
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
          ["Finish reason", result.finish_reason ?? "Not reported"],
          ["Execution source", "Playground"],
        ]} />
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

function Runner({ prompts, prompt, link, onPrompt, versions, canInspectTraces, canReadConfig, refocus }: {
  prompts: PromptSummary[]; prompt: string; link: LinkRequest | null; onPrompt: (key: string) => void;
  versions: Version[]; canInspectTraces: boolean; canReadConfig: boolean; refocus: boolean;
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

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || version === undefined || !message.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await adminApi.runPlayground(prompt, version, message.trim()));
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
                  {versions.map((item) => <option key={item.id} value={item.version}>Version {item.version} · {item.status}</option>)}
                </select>
              </div>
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

function Workbench({ prompts, prompt, link, onPrompt, canInspectTraces, canReadConfig, refocus }: {
  prompts: PromptSummary[]; prompt: string; link: LinkRequest | null; onPrompt: (key: string) => void;
  canInspectTraces: boolean; canReadConfig: boolean; refocus: boolean;
}) {
  const load = useCallback(() => prompt ? adminApi.versions(prompt) : Promise.resolve<Version[]>([]), [prompt]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <Loading label="Loading prompt versions…" />;
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  return <Runner prompts={prompts} prompt={prompt} link={link} onPrompt={onPrompt} versions={remote.data}
    canInspectTraces={canInspectTraces} canReadConfig={canReadConfig} refocus={refocus} />;
}

export function PlaygroundPage({ canInspectTraces = false, canReadConfig = false }: {
  canInspectTraces?: boolean; canReadConfig?: boolean;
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
          link={selectedPrompt !== "" && selectedPrompt === link.promptKey ? link : null}
          onPrompt={(key) => { setRefocus(true); setPrompt(key); }}
          canInspectTraces={canInspectTraces} canReadConfig={canReadConfig} refocus={refocus} />
      )}
    </>
  );
}
