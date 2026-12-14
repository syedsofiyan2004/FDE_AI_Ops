import { Pencil, RotateCcw } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import { AdminApiError, adminApi, type RuntimeSettings, type RuntimeVersion } from "@/features/admin/api";
import { changedSettings, defaultRetrieval, formatSetting, settingFields } from "@/features/admin/runtime-format";
import { requestedRevision, revisionQuery, selectRevision } from "@/features/admin/revision-selection";
import { RuntimeSettingsSummary } from "@/features/admin/RuntimeSettingsSummary";
import { SettingsComparison } from "@/features/admin/SettingsComparison";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const numericFields = [
  { field: "temperature", label: "Temperature", min: 0, max: 2, step: "any" },
  { field: "max_output_tokens", label: "Maximum output tokens", min: 1, max: 4096, step: "1" },
  { field: "timeout_seconds", label: "Request timeout (seconds)", min: 1, max: 600, step: "any" },
] as const;
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

/** A stale write (HTTP 409) means someone saved first. Offer the one action that recovers: reload the history. */
function StaleNotice({ error, reload }: { error: unknown; reload: () => void }) {
  if (!(error instanceof AdminApiError) || error.status !== 409) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-md border bg-muted/60 p-3 text-sm">
      <p className="min-w-0 flex-1 text-muted-foreground">
        Another change was saved first, so nothing was written. Reload the history, review the new active settings, then try again.
      </p>
      <Button type="button" variant="outline" size="sm" onClick={reload}>Reload history</Button>
    </div>
  );
}

function EditSettings({ current, close, saved, reload }: {
  current: RuntimeVersion; close: () => void; saved: (version: RuntimeVersion) => void; reload: () => void;
}) {
  const { remote, retry } = useRemote(adminApi.localModels);
  const [provider, setProvider] = useState(current.settings.provider ?? "ollama");
  const [values, setValues] = useState({
    model: current.settings.model,
    temperature: String(current.settings.temperature ?? 0.2),
    max_output_tokens: String(current.settings.max_output_tokens),
    timeout_seconds: String(current.settings.timeout_seconds),
    keep_alive: current.settings.keep_alive ?? "10m",
  });
  const retrieval = current.settings.retrieval ?? defaultRetrieval;
  const [grounded, setGrounded] = useState({
    mode: retrieval.mode,
    top_k: String(retrieval.top_k),
    min_similarity: String(retrieval.min_similarity),
    min_support: String(retrieval.min_support),
    max_context_chars: String(retrieval.max_context_chars),
    context_window: current.settings.context_window ? String(current.settings.context_window) : "",
    seed: current.settings.seed === null || current.settings.seed === undefined ? "" : String(current.settings.seed),
  });
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const bedrock = remote.state === "ready" ? remote.data.bedrock : undefined;
  const ollamaModels = remote.state === "ready" ? remote.data.models : [];
  const bedrockModels = bedrock?.models ?? (bedrock ? [{
    id: bedrock.model, label: bedrock.model, routing: "", temperature_supported: true,
  }] : []);
  const selectedBedrock = bedrockModels.find((model) => model.id === values.model);
  const models = provider === "ollama" ? ollamaModels.map((id) => ({ id, label: id })) : bedrockModels;
  const validModel = models.some((model) => model.id === values.model);
  const bedrockSelected = provider === "bedrock";
  const usesModelTemperature = bedrockSelected && selectedBedrock?.temperature_supported === false;
  const limits = bedrockSelected && bedrock ? {
    temperature: 1,
    max_output_tokens: bedrock.max_output_tokens,
    timeout_seconds: bedrock.max_timeout_seconds,
  } : undefined;
  const proposed: RuntimeSettings = {
    ...values,
    ...(bedrockSelected ? { provider: "bedrock" as const } : {}),
    keep_alive: bedrockSelected ? null : values.keep_alive,
    temperature: usesModelTemperature ? null : Number(values.temperature),
    max_output_tokens: Number(values.max_output_tokens),
    timeout_seconds: Number(values.timeout_seconds),
    // Bedrock has no context-window or seed option; earlier settings stay unchanged otherwise.
    context_window: bedrockSelected || !grounded.context_window ? null : Number(grounded.context_window),
    seed: bedrockSelected || grounded.seed === "" ? null : Number(grounded.seed),
    retrieval: {
      ...retrieval,
      mode: grounded.mode,
      top_k: Number(grounded.top_k),
      min_similarity: Number(grounded.min_similarity),
      min_support: Number(grounded.min_support),
      max_context_chars: Number(grounded.max_context_chars),
    },
  };
  const changes = changedSettings(current.settings, proposed);

  function update(field: keyof typeof values, value: string) {
    setValues((previous) => ({ ...previous, [field]: value }));
  }

  function selectProvider(value: string) {
    if (value === "bedrock" && bedrock) {
      setProvider("bedrock");
      setValues((previous) => ({
        ...previous,
        model: bedrock.model,
        temperature: String(Math.min(Number(previous.temperature), 1)),
        max_output_tokens: String(Math.min(Number(previous.max_output_tokens), bedrock.max_output_tokens)),
        timeout_seconds: String(Math.min(Number(previous.timeout_seconds), bedrock.max_timeout_seconds)),
      }));
    } else if (value === "ollama") {
      setProvider("ollama");
      update("model", ollamaModels.includes(current.settings.model)
        ? current.settings.model : ollamaModels[0] ?? "");
    }
    setError(null);
  }

  function invalid(field: keyof RuntimeSettings | "change_note") {
    return error instanceof AdminApiError && (error.invalidFields.includes(field) ||
      (field === "model" && error.code?.startsWith("configuration_model_")));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !validModel || !note.trim()) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.saveRuntime(proposed, note.trim(), current.version));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title="Edit runtime settings" description="Saving creates a new revision and applies it to the next execution.">
      {remote.state === "loading" && <Loading label="Checking eligible models…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
          {error !== null && <Problem error={error} />}
          <div className="space-y-1.5">
            <Label htmlFor="runtime-provider">Provider</Label>
            <select id="runtime-provider" className={selectClass} value={provider}
              onChange={(event) => selectProvider(event.target.value)}>
              <option value="ollama">Ollama</option>
              <option value="bedrock" disabled={!bedrock}>Amazon Bedrock</option>
            </select>
            {bedrockSelected && bedrock && <p className="text-xs text-muted-foreground">
              {bedrock.region} · Synthetic data only. Saving does not test inference access.
            </p>}
            {!bedrock && <p className="text-xs text-muted-foreground">Bedrock is unavailable on this installation.</p>}
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="runtime-model">{bedrockSelected ? "Bedrock model" : "Local model"}</Label>
            <select id="runtime-model" className={selectClass} value={validModel ? values.model : ""}
              aria-invalid={invalid("model")} required onChange={(event) => update("model", event.target.value)}>
              {!validModel && <option value="" disabled>{models.length ? "Select an eligible model" : "No eligible models"}</option>}
              {models.map((model) => <option key={model.id} value={model.id}>{model.label}</option>)}
            </select>
            {bedrockSelected && selectedBedrock?.routing &&
              <p className="text-xs text-muted-foreground">Inference routing · {selectedBedrock.routing}</p>}
            {bedrockSelected && selectedBedrock &&
              <p className="text-xs text-muted-foreground">
                {selectedBedrock.knowledge_bases?.length
                  ? `Knowledge excerpts allowed for ${selectedBedrock.knowledge_bases.join(", ")}. Other knowledge-bound prompts are refused.`
                  : "Knowledge excerpts are not authorized for this model. Knowledge-bound prompts are refused; unbound prompts still run."}
              </p>}
            {!bedrockSelected && remote.data.ollama_available === false &&
              <p className="text-xs text-muted-foreground">The local Ollama catalog could not be reached.</p>}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {numericFields.filter(({ field }) => field !== "temperature" || !usesModelTemperature).map(({ field, label, min, max, step }) => {
              const maximum = limits?.[field] ?? max;
              return (
              <div key={field} className="space-y-1.5">
                <Label htmlFor={`runtime-${field}`}>{label}</Label>
                <Input id={`runtime-${field}`} type="number" min={min} max={maximum} step={step} required
                  aria-invalid={invalid(field)} value={values[field]} aria-describedby={`range-${field}`}
                  onChange={(event) => update(field, event.target.value)} />
                <p id={`range-${field}`} className="text-xs text-muted-foreground">{min} to {maximum.toLocaleString()}</p>
              </div>
              );
            })}
            {!bedrockSelected && <div className="space-y-1.5">
              <Label htmlFor="runtime-keep-alive">Keep-alive</Label>
              <Input id="runtime-keep-alive" aria-describedby="keep-alive-help" required
                aria-invalid={invalid("keep_alive")} pattern="-?[0-9]{1,9}[smh]?" value={values.keep_alive}
                onChange={(event) => update("keep_alive", event.target.value)} />
              <p id="keep-alive-help" className="text-xs text-muted-foreground">For example, 10m, 0 to unload, or -1 to keep loaded.</p>
            </div>}
          </div>
          <details className="rounded-md border p-3 text-sm">
            <summary className="w-fit cursor-pointer font-medium">Grounded answers (knowledge bases)</summary>
            <p className="mt-2 text-xs text-muted-foreground">Used only by prompt versions bound to a knowledge base. Answers below the support threshold are withheld rather than shown.</p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="runtime-retrieval-mode">Search method</Label>
                <select id="runtime-retrieval-mode" className={selectClass} value={grounded.mode}
                  onChange={(event) => setGrounded((previous) => ({ ...previous, mode: event.target.value === "dense" ? "dense" : "hybrid" }))}>
                  <option value="hybrid">Hybrid (keywords and meaning)</option>
                  <option value="dense">Semantic only</option>
                </select>
              </div>
              {([
                ["top_k", "Passages per answer", 1, 8, 1],
                ["min_similarity", "Minimum similarity to answer", 0, 1, 0.01],
                ["min_support", "Minimum support to show an answer", 0, 1, 0.01],
                ["max_context_chars", "Context budget (characters)", 500, 60000, 100],
              ] as const).map(([field, label, min, max, step]) => (
                <div key={field} className="space-y-1.5">
                  <Label htmlFor={`runtime-${field}`}>{label}</Label>
                  <Input id={`runtime-${field}`} type="number" min={min} max={max} step={step} required value={grounded[field]}
                    aria-invalid={invalid("retrieval")} onChange={(event) => setGrounded((previous) => ({ ...previous, [field]: event.target.value }))} />
                </div>
              ))}
              {!bedrockSelected && (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="runtime-context-window">Context window (tokens)</Label>
                    <Input id="runtime-context-window" type="number" min={2048} max={32768} step={1024} value={grounded.context_window}
                      placeholder="8192" aria-invalid={invalid("context_window")}
                      onChange={(event) => setGrounded((previous) => ({ ...previous, context_window: event.target.value }))} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="runtime-seed">Seed <span className="text-muted-foreground">(optional)</span></Label>
                    <Input id="runtime-seed" type="number" min={0} max={2147483647} step={1} value={grounded.seed}
                      aria-invalid={invalid("seed")} onChange={(event) => setGrounded((previous) => ({ ...previous, seed: event.target.value }))} />
                  </div>
                </>
              )}
            </div>
          </details>
          <div className="space-y-1.5">
            <Label htmlFor="runtime-change-note">Change note</Label>
            <Textarea id="runtime-change-note" value={note} maxLength={1000} required
              aria-invalid={invalid("change_note")} onChange={(event) => setNote(event.target.value)} />
          </div>
          <section aria-label="Review before saving" className="rounded-md border bg-muted/60 p-3 text-sm">
            <h3 className="font-medium">Review before saving</h3>
            {changes.length === 0 ? (
              <p className="mt-1 text-muted-foreground">No setting differs from the active v{current.version} yet.</p>
            ) : (
              <ul className="mt-1 space-y-0.5">
                {changes.map((key) => (
                  <li key={key}>
                    {settingFields.find((entry) => entry.key === key)?.label}:{" "}
                    <span className="text-muted-foreground">{formatSetting(key, current.settings)}</span> →{" "}
                    <span className="font-medium">{formatSetting(key, proposed)}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-2 text-xs text-muted-foreground">
              Saving creates version {current.version + 1} and applies it to the next reference application and Playground execution.
              Version {current.version} stays in the history.
            </p>
          </section>
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" onClick={close} disabled={busy}>Cancel</Button>
            <Button disabled={busy || !validModel || !note.trim()}>{busy ? "Saving…" : "Save configuration"}</Button>
          </div>
          <StaleNotice error={error} reload={reload} />
        </form>
      )}
    </Dialog>
  );
}

function RestoreSettings({ version, active, close, saved, reload }: {
  version: RuntimeVersion; active: RuntimeVersion; close: () => void; saved: (version: RuntimeVersion) => void; reload: () => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const differing = changedSettings(active.settings, version.settings);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !note.trim()) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.restoreRuntime(version.version, note.trim(), active.version));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open wide onOpenChange={(open) => { if (!open && !busy) close(); }}
      title={`Restore version ${version.version}`}
      description="Copies the previous model settings into a new active revision. The published prompt and policy text do not change.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <SettingsComparison caption={`Settings now compared with settings after restoring version ${version.version}`}
          leftLabel={`Active now (v${active.version})`} rightLabel={`After restore (new v${active.version + 1})`}
          left={active.settings} right={version.settings} />
        <p className="text-sm text-muted-foreground">
          {differing.length === 0
            ? "These settings are identical to the active revision. Restoring still creates a new revision."
            : `${differing.length} ${differing.length === 1 ? "setting changes" : "settings change"}. `}
          The next reference application and Playground execution will use the restored values. Version {version.version} and the rest of the history are kept.
        </p>
        <div className="space-y-1.5">
          <Label htmlFor="runtime-restore-note">Change note</Label>
          <Textarea id="runtime-restore-note" value={note} maxLength={1000} required
            onChange={(event) => setNote(event.target.value)} />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" onClick={close} disabled={busy}>Cancel</Button>
          <Button disabled={busy || !note.trim()}>{busy ? "Restoring…" : "Confirm restore"}</Button>
        </div>
        <StaleNotice error={error} reload={reload} />
      </form>
    </Dialog>
  );
}

export function ConfigurationPage({ canWrite, canReadAudit = false }: { canWrite: boolean; canReadAudit?: boolean }) {
  const { remote, retry, setRemote } = useRemote(adminApi.runtimeHistory);
  const [selection, setSelection] = useState(() => requestedRevision(window.location.search));
  const [editing, edit] = useState(false);
  const [restoring, restore] = useState<RuntimeVersion | null>(null);
  const [notice, setNotice] = useState("");
  const active = remote.state === "ready" ? remote.data.find((entry) => entry.is_active) : undefined;
  const selected = remote.state === "ready"
    ? selectRevision(remote.data, selection, active) : undefined;

  function select(version: RuntimeVersion) {
    setSelection({ version: String(version.version), id: version.id });
    window.history.replaceState(null, "", `/admin/configuration${revisionQuery(version.version, version.id)}`);
  }

  function reload() {
    edit(false);
    restore(null);
    setNotice("");
    retry();
  }

  function saved(version: RuntimeVersion) {
    if (remote.state !== "ready") return;
    setRemote({ state: "ready", data: [version, ...remote.data.map((entry) => ({ ...entry, is_active: false }))] });
    select(version);
    edit(false);
    restore(null);
    setNotice(`Configuration version ${version.version} is now active.`);
  }

  return (
    <>
      <PageHeader section="Manage AI" title="Runtime Configuration"
        description="Choose the provider and model for AI executions. Inspect earlier revisions and restore a working configuration."
        actions={active && canWrite && (selection === null || selected) && <Button onClick={() => edit(true)}><Pencil aria-hidden="true" /> Edit settings</Button>} />
      <Notice tone="info">
        <p>
          Changes apply to the next execution, with no restart or redeployment. Saving or restoring creates a new
          revision; earlier revisions are never overwritten. Change or roll back policy text in Prompt Management.
        </p>
      </Notice>
      {notice && <p role="status" className="rounded-md border border-success-border bg-success-soft p-3 text-sm font-medium text-success">{notice}</p>}
      {remote.state === "loading" && <Loading label="Loading configuration…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[17rem_minmax(0,1fr)]">
          <Card>
            <CardContent className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-base font-semibold">Version history</h2>
                <Button variant="ghost" size="sm" onClick={() => { setNotice(""); retry(); }}>Refresh</Button>
              </div>
              {remote.data.length === 0 && <p className="text-sm text-muted-foreground">No configuration versions yet.</p>}
              <ul className="space-y-1.5">
                {remote.data.map((entry) => {
                  const isSelected = selected?.version === entry.version;
                  const base = `config-${entry.id}`;
                  const note = entry.change_note.split("\n")[0] ?? "";
                  return (
                    <li key={entry.id}>
                      <button type="button" aria-pressed={isSelected} aria-labelledby={`${base}-title`} aria-describedby={`${base}-meta`}
                        className={cn("relative flex w-full flex-col gap-0.5 rounded-md border px-3 py-2 text-left transition-colors duration-150 before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-primary before:transition-opacity before:duration-150 hover:bg-muted",
                          isSelected ? "border-primary/40 bg-secondary before:opacity-100" : "border-transparent before:opacity-0")}
                        onClick={() => select(entry)}>
                        <span id={`${base}-title`} className="flex items-center justify-between gap-2 text-sm font-medium">
                          Version {entry.version}{" "}
                          {entry.is_active && <StatusPill tone="success">Active</StatusPill>}
                        </span>
                        <span id={`${base}-meta`} className="line-clamp-2 text-xs text-muted-foreground">
                          {note || "No note"}{entry.restored_from_version !== null && ` · Restored from v${entry.restored_from_version}`} · {dateFormat.format(new Date(entry.created_at))}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-4">
              {!selected && <p role="status" className="text-sm text-muted-foreground">
                {selection ? "The requested configuration revision is missing or does not match this registry. No revision was selected."
                  : "No active runtime configuration."}
              </p>}
              {selected && <>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">Selected revision</p>
                    <h2 className="mt-1 text-lg font-semibold">{selected.is_active ? "Current settings" : "Saved settings"} · v{selected.version}</h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      <time dateTime={selected.created_at}>{dateFormat.format(new Date(selected.created_at))}</time>
                      {selected.restored_from_version !== null && ` · Restored from v${selected.restored_from_version}`}
                    </p>
                  </div>
                  {selected.is_active ? <StatusPill tone="success">Active now</StatusPill>
                    : active && <StatusPill tone="info">Active is v{active.version}</StatusPill>}
                </div>
                {selected.is_active || !active ? <RuntimeSettingsSummary settings={selected.settings} /> : (
                  <div className="space-y-2">
                    <h3 className="text-sm font-semibold">Compare with the active settings</h3>
                    <SettingsComparison caption={`Version ${selected.version} compared with the active version ${active.version}`}
                      leftLabel={`Selected (v${selected.version})`} rightLabel={`Active (v${active.version})`}
                      left={selected.settings} right={active.settings} />
                  </div>
                )}
                <div className="border-t pt-4">
                  <h3 className="text-sm font-semibold">Change note</h3>
                  <p className="mt-1 text-sm whitespace-pre-wrap break-words text-muted-foreground">{selected.change_note}</p>
                </div>
                {!selected.is_active && active && canWrite && (
                  <p className="text-sm text-muted-foreground">
                    Restoring version {selected.version} copies these values into a new active revision (v{active.version + 1}). The next
                    execution uses them; nothing is deleted.
                  </p>
                )}
                <div className="flex flex-wrap items-center gap-2">
                  {canWrite && active && !selected.is_active && <Button variant="outline" onClick={() => restore(selected)}>
                    <RotateCcw aria-hidden="true" /> Restore settings
                  </Button>}
                  {canReadAudit && (
                    <Button variant="ghost" asChild>
                      <a href="/admin/audit?target=runtime_config_version">View configuration audit events</a>
                    </Button>
                  )}
                </div>
              </>}
            </CardContent>
          </Card>
        </div>
      )}
      {editing && active && <EditSettings current={active} saved={saved} close={() => edit(false)} reload={reload} />}
      {restoring && active && <RestoreSettings version={restoring} active={active}
        saved={saved} close={() => restore(null)} reload={reload} />}
    </>
  );
}
