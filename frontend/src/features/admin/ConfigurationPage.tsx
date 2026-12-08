import { Pencil, RotateCcw } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { AdminApiError, adminApi, type RuntimeSettings, type RuntimeVersion } from "@/features/admin/api";
import { RuntimeSettingsSummary } from "@/features/admin/RuntimeSettingsSummary";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const numericFields = [
  { field: "temperature", label: "Temperature", min: 0, max: 2, step: "any" },
  { field: "max_output_tokens", label: "Maximum output tokens", min: 1, max: 4096, step: "1" },
  { field: "timeout_seconds", label: "Request timeout (seconds)", min: 1, max: 600, step: "any" },
] as const;
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function EditSettings({ current, close, saved }: {
  current: RuntimeVersion; close: () => void; saved: (version: RuntimeVersion) => void;
}) {
  const { remote, retry } = useRemote(adminApi.localModels);
  const [values, setValues] = useState({
    model: current.settings.model,
    temperature: String(current.settings.temperature),
    max_output_tokens: String(current.settings.max_output_tokens),
    timeout_seconds: String(current.settings.timeout_seconds),
    keep_alive: current.settings.keep_alive,
  });
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const models = remote.state === "ready" ? remote.data.models : [];
  const validModel = models.includes(values.model);

  function update(field: keyof RuntimeSettings, value: string) {
    setValues((previous) => ({ ...previous, [field]: value }));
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
      saved(await adminApi.saveRuntime({
        ...values,
        temperature: Number(values.temperature),
        max_output_tokens: Number(values.max_output_tokens),
        timeout_seconds: Number(values.timeout_seconds),
      }, note.trim(), current.version));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title="Edit runtime settings" description="Saving creates a new revision and applies it to the next execution.">
      {remote.state === "loading" && <Loading label="Checking installed models…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
          {error !== null && <Problem error={error} />}
          <div className="space-y-1.5">
            <Label htmlFor="runtime-model">Local model</Label>
            <select id="runtime-model" className={selectClass} value={validModel ? values.model : ""}
              aria-invalid={invalid("model")} required onChange={(event) => update("model", event.target.value)}>
              {!validModel && <option value="" disabled>{models.length ? "Select an installed model" : "No local models installed"}</option>}
              {models.map((model) => <option key={model} value={model}>{model}</option>)}
            </select>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {numericFields.map(({ field, label, min, max, step }) => (
              <div key={field} className="space-y-1.5">
                <Label htmlFor={`runtime-${field}`}>{label}</Label>
                <Input id={`runtime-${field}`} type="number" min={min} max={max} step={step} required
                  aria-invalid={invalid(field)} value={values[field]} aria-describedby={`range-${field}`}
                  onChange={(event) => update(field, event.target.value)} />
                <p id={`range-${field}`} className="text-xs text-muted-foreground">{min} to {max.toLocaleString()}</p>
              </div>
            ))}
            <div className="space-y-1.5">
              <Label htmlFor="runtime-keep-alive">Keep-alive</Label>
              <Input id="runtime-keep-alive" aria-describedby="keep-alive-help" required
                aria-invalid={invalid("keep_alive")} pattern="-?[0-9]{1,9}[smh]?" value={values.keep_alive}
                onChange={(event) => update("keep_alive", event.target.value)} />
              <p id="keep-alive-help" className="text-xs text-muted-foreground">For example, 10m, 0 to unload, or -1 to keep loaded.</p>
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="runtime-change-note">Change note</Label>
            <Textarea id="runtime-change-note" value={note} maxLength={1000} required
              aria-invalid={invalid("change_note")} onChange={(event) => setNote(event.target.value)} />
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" onClick={close} disabled={busy}>Cancel</Button>
            <Button disabled={busy || !validModel || !note.trim()}>{busy ? "Saving…" : "Save configuration"}</Button>
          </div>
          {error instanceof AdminApiError && error.status === 409 &&
            <p className="text-xs text-muted-foreground">Close this dialog and refresh the history before saving.</p>}
        </form>
      )}
    </Dialog>
  );
}

function RestoreSettings({ version, active, close, saved }: {
  version: RuntimeVersion; active: number; close: () => void; saved: (version: RuntimeVersion) => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !note.trim()) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.restoreRuntime(version.version, note.trim(), active));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title={`Restore version ${version.version}`}
      description="The previous settings will be copied into a new active revision. Existing history is preserved.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="space-y-1.5">
          <Label htmlFor="runtime-restore-note">Change note</Label>
          <Textarea id="runtime-restore-note" value={note} maxLength={1000} required
            onChange={(event) => setNote(event.target.value)} />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" onClick={close} disabled={busy}>Cancel</Button>
          <Button disabled={busy || !note.trim()}>{busy ? "Restoring…" : "Confirm restore"}</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function ConfigurationPage({ canWrite }: { canWrite: boolean }) {
  const { remote, retry, setRemote } = useRemote(adminApi.runtimeHistory);
  const [selection, select] = useState<number | null>(
    () => Number(new URLSearchParams(window.location.search).get("version")) || null);
  const [editing, edit] = useState(false);
  const [restoring, restore] = useState<RuntimeVersion | null>(null);
  const [notice, setNotice] = useState("");
  const active = remote.state === "ready" ? remote.data.find((entry) => entry.is_active) : undefined;
  const selected = remote.state === "ready"
    ? remote.data.find((entry) => entry.version === selection) ?? active : undefined;

  function saved(version: RuntimeVersion) {
    if (remote.state !== "ready") return;
    setRemote({ state: "ready", data: [version, ...remote.data.map((entry) => ({ ...entry, is_active: false }))] });
    select(version.version);
    edit(false);
    restore(null);
    setNotice(`Configuration version ${version.version} is now active.`);
  }

  return (
    <>
      <PageHeader section="Runtime management" title="Configuration"
        description="Review the settings applied to the assistant and playground. Changes take effect on the next execution."
        actions={active && canWrite && <Button onClick={() => edit(true)}><Pencil aria-hidden="true" /> Edit settings</Button>} />
      {notice && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-900">{notice}</p>}
      {remote.state === "loading" && <Loading label="Loading configuration…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <div className="grid items-start gap-4 xl:grid-cols-[minmax(14rem,0.65fr)_minmax(0,1.35fr)]">
          <Card>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-semibold">Version history</h2>
                <Button variant="ghost" size="sm" onClick={() => { setNotice(""); retry(); }}>Refresh</Button>
              </div>
              {remote.data.length === 0 && <p className="text-sm text-muted-foreground">No configuration versions yet.</p>}
              <ul className="space-y-2">
                {remote.data.map((entry) => (
                  <li key={entry.id}>
                    <button type="button" aria-pressed={selected?.version === entry.version}
                      className={cn("flex w-full items-center justify-between gap-2 rounded-md border px-3 py-2 text-left text-sm font-medium outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring",
                        selected?.version === entry.version && "border-primary/40 bg-secondary text-secondary-foreground")}
                      onClick={() => select(entry.version)}>
                      Version {entry.version}
                      {entry.is_active && <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-xs text-emerald-900">Active</span>}
                    </button>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-4">
              {!selected && <p className="text-sm text-muted-foreground">No active runtime configuration.</p>}
              {selected && <>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold">{selected.is_active ? "Current settings" : "Saved settings"} · v{selected.version}</h2>
                    <p className="text-sm text-muted-foreground">
                      <time dateTime={selected.created_at}>{dateFormat.format(new Date(selected.created_at))}</time>
                      {selected.restored_from_version !== null && ` · Restored from v${selected.restored_from_version}`}
                    </p>
                  </div>
                  {canWrite && active && !selected.is_active && <Button variant="outline" onClick={() => restore(selected)}>
                    <RotateCcw aria-hidden="true" /> Restore settings
                  </Button>}
                </div>
                <RuntimeSettingsSummary settings={selected.settings} />
                <div className="border-t pt-4">
                  <h3 className="text-sm font-semibold">Change note</h3>
                  <p className="mt-1 text-sm whitespace-pre-wrap break-words text-muted-foreground">{selected.change_note}</p>
                </div>
              </>}
            </CardContent>
          </Card>
        </div>
      )}
      {editing && active && <EditSettings current={active} saved={saved} close={() => edit(false)} />}
      {restoring && active && <RestoreSettings version={restoring} active={active.version}
        saved={saved} close={() => restore(null)} />}
    </>
  );
}
