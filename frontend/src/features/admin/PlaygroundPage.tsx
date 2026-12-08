import { FlaskConical, Play } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { adminApi, type PlaygroundResult, type Version } from "@/features/admin/api";
import { RuntimeSettingsSummary } from "@/features/admin/RuntimeSettingsSummary";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";

function RunResult({ result }: { result: PlaygroundResult }) {
  const { prompt, configuration, usage } = result;
  return (
    <Card>
      <CardContent className="space-y-5">
        <div>
          <h2 className="text-lg font-semibold">Model reply</h2>
          <p className="mt-1 text-sm text-muted-foreground"><code>{prompt.key}</code> · Prompt v{prompt.version} · Configuration v{configuration.version}</p>
        </div>
        <p className="rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">{result.reply || "The model returned no text."}</p>
        <RuntimeSettingsSummary settings={configuration.settings} />
        <dl className="space-y-2 border-t pt-4 text-sm">
          <div className="flex flex-wrap gap-x-2"><dt className="text-muted-foreground">Latency</dt><dd>{result.latency_ms} ms</dd></div>
          <div className="flex flex-wrap gap-x-2"><dt className="text-muted-foreground">Tokens (input / output)</dt><dd>{usage.input_tokens ?? "—"} / {usage.output_tokens ?? "—"}</dd></div>
          {result.finish_reason && <div className="flex flex-wrap gap-x-2"><dt className="text-muted-foreground">Finish reason</dt><dd>{result.finish_reason}</dd></div>}
          <div className="flex flex-wrap gap-x-2"><dt className="text-muted-foreground">Execution source</dt><dd>Admin playground</dd></div>
          <div><dt className="text-muted-foreground">Reference ID</dt><dd><code className="text-xs break-all">{result.trace_id}</code></dd></div>
        </dl>
      </CardContent>
    </Card>
  );
}

function Runner({ promptKey, versions }: { promptKey: string; versions: Version[] }) {
  const [version, select] = useState(versions.find((entry) => entry.status === "active")?.version ?? versions[0]?.version);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PlaygroundResult | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || version === undefined || !message.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await adminApi.runPlayground(promptKey, version, message.trim()));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        <div className="space-y-1.5">
          <Label htmlFor="playground-version">Prompt version</Label>
          <select id="playground-version" className={selectClass} value={version ?? ""} disabled={busy || versions.length === 0}
            onChange={(event) => { select(Number(event.target.value)); setError(null); setResult(null); }}>
            {!versions.length && <option value="">No saved versions</option>}
            {versions.map((item) => <option key={item.id} value={item.version}>Version {item.version} · {item.status}</option>)}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="playground-message">Test message</Label>
          <Textarea id="playground-message" className="min-h-28" maxLength={2000} required disabled={busy}
            aria-describedby="playground-message-help" value={message} onChange={(event) => setMessage(event.target.value)} />
          <p id="playground-message-help" className="text-xs text-muted-foreground">One message per run. Use synthetic content only.</p>
        </div>
        <Button disabled={busy || version === undefined || !message.trim()}>
          <Play aria-hidden="true" /> {busy ? "Running…" : "Run test"}
        </Button>
      </form>
      {busy && <Loading label="Waiting for the local model…" />}
      {error !== null && <Problem error={error} />}
      {result && <div aria-live="polite"><RunResult result={result} /></div>}
    </>
  );
}

function PromptVersions({ promptKey }: { promptKey: string }) {
  const load = useCallback(() => adminApi.versions(promptKey), [promptKey]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <Loading label="Loading prompt versions…" />;
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  return <Runner promptKey={promptKey} versions={remote.data} />;
}

export function PlaygroundPage() {
  const { remote, retry } = useRemote(adminApi.prompts);
  const [prompt, selectPrompt] = useState("");
  return (
    <>
      <PageHeader section="Prompt testing" title="Playground"
        description="Try a saved prompt version, including a draft, with the current runtime configuration. Running a test doesn’t publish anything or save the conversation." />
      {remote.state === "loading" && <Loading label="Loading prompts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="max-w-3xl">
          <CardContent className="space-y-4">
            <h2 className="flex items-center gap-2 text-lg font-semibold"><FlaskConical className="size-5 text-primary" aria-hidden="true" /> Test a prompt</h2>
            <div className="space-y-1.5">
              <Label htmlFor="playground-prompt">Prompt</Label>
              <select id="playground-prompt" className={selectClass} value={prompt}
                disabled={!remote.data.length} onChange={(event) => selectPrompt(event.target.value)}>
                <option value="">{remote.data.length ? "Select a prompt" : "No prompts available"}</option>
                {remote.data.map((item) => <option key={item.id} value={item.key}>{item.name}</option>)}
              </select>
            </div>
            {prompt && <PromptVersions key={prompt} promptKey={prompt} />}
          </CardContent>
        </Card>
      )}
    </>
  );
}
