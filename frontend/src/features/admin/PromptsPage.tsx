import { ArrowLeft, ArrowRight, CopyPlus, FileText, GitCompare, Plus, RotateCcw, Send } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { adminApi, type CurrentUser, type PromptSummary, type Version } from "@/features/admin/api";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const formatDate = (date: string) => dateFormat.format(new Date(date));
const promptPath = (key: string) => `/admin/prompts/${encodeURIComponent(key)}`;

function Status({ status }: { status: Version["status"] }) {
  const styles = {
    active: "bg-emerald-100 text-emerald-900",
    draft: "bg-amber-100 text-amber-900",
    archived: "bg-slate-100 text-slate-700",
  };
  return <span className={cn("rounded-full px-2.5 py-1 text-xs font-medium capitalize", styles[status])}>{status}</span>;
}

function CreatePromptDialog({ close }: { close: () => void }) {
  const [name, setName] = useState("");
  const [key, setKey] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const created = await adminApi.createPrompt({ name, key, description });
      window.location.assign(promptPath(created.key));
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title="Create prompt" description="Create a prompt record, then add its first draft version.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="space-y-2">
          <Label htmlFor="prompt-name">Name</Label>
          <Input id="prompt-name" required maxLength={200} value={name} onChange={(event) => setName(event.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="prompt-key">Prompt key</Label>
          <Input id="prompt-key" required maxLength={100} pattern="[a-z0-9][a-z0-9\-]*[a-z0-9]"
            aria-describedby="prompt-key-help" value={key} onChange={(event) => setKey(event.target.value)} />
          <p id="prompt-key-help" className="text-xs text-muted-foreground">Use at least two lowercase letters or digits; hyphens can appear between them.</p>
        </div>
        <div className="space-y-2">
          <Label htmlFor="prompt-description">Description <span className="text-muted-foreground">(optional)</span></Label>
          <Textarea id="prompt-description" maxLength={1000} value={description}
            onChange={(event) => setDescription(event.target.value)} />
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button disabled={busy || !name.trim() || !key}>Create prompt</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function PromptListPage({ user }: { user: CurrentUser }) {
  const { remote, retry } = useRemote(adminApi.prompts);
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader section="Prompt registry" title="Prompts"
        description="Review the instructions your assistants use. Create a draft, compare revisions, and publish when ready."
        actions={user.permissions.includes("prompts:write") &&
          <Button onClick={() => setCreating(true)}><Plus aria-hidden="true" /> New prompt</Button>} />
      {remote.state === "loading" && <Loading label="Loading prompts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="gap-0 overflow-hidden py-0">
          {remote.data.length ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[35rem] text-left text-sm">
                <caption className="sr-only">Prompt registry</caption>
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>{["Prompt", "Active version", "Latest version", "Last change"].map((label) =>
                    <th key={label} scope="col" className="px-5 py-3 font-semibold">{label}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {remote.data.map((prompt) => (
                    <tr key={prompt.id} className="hover:bg-muted/50">
                      <td className="px-5 py-4">
                        <a className="font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2"
                          href={promptPath(prompt.key)}>{prompt.name}</a>
                        <p className="mt-1 text-xs break-all text-muted-foreground">{prompt.key}</p>
                      </td>
                      <td className="px-5 py-4">
                        {prompt.active_version === null ? "Not published" : `v${prompt.active_version}`}
                      </td>
                      <td className="px-5 py-4">{prompt.latest_version === null ? "—" : `v${prompt.latest_version}`}</td>
                      <td className="px-5 py-4 whitespace-nowrap text-muted-foreground">
                        <time dateTime={prompt.updated_at}>{formatDate(prompt.updated_at)}</time>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <CardContent className="py-8 text-sm text-muted-foreground">No prompts have been created.</CardContent>}
        </Card>
      )}
      {creating && <CreatePromptDialog close={() => setCreating(false)} />}
    </>
  );
}

function VersionEditor({ promptKey, source, close, saved }: {
  promptKey: string; source: Version | null; close: () => void; saved: (version: Version) => void;
}) {
  const [text, setText] = useState(source?.system_prompt ?? "");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.createVersion(promptKey, text, note, source?.version ?? null));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardContent>
        <h2 className="text-lg font-semibold">New draft{source && ` from v${source.version}`}</h2>
        <p className="mt-1 mb-5 text-sm text-muted-foreground">Once saved, this version cannot be edited.</p>
        <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
          {error !== null && <Problem error={error} />}
          <div className="space-y-2">
            <Label htmlFor="system-prompt">Business instructions</Label>
            <Textarea id="system-prompt" className="min-h-48 font-mono leading-6" value={text}
              onChange={(event) => setText(event.target.value)} maxLength={12000} required />
            <p className="text-xs text-muted-foreground">Describe business behavior here. Application permissions, tools, and data handling are not controlled by this text. Use synthetic content only.</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="draft-note">Draft note <span className="text-muted-foreground">(optional)</span></Label>
            <Input id="draft-note" value={note} onChange={(event) => setNote(event.target.value)} maxLength={1000} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy || !text.trim()}>{busy ? "Saving…" : "Save draft"}</Button>
            <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function PublishDialog({ promptKey, version, close, saved }: {
  promptKey: string; version: Version; close: () => void; saved: (version: Version) => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const rollback = version.status === "archived";
  const verb = rollback ? "Roll back" : "Publish";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!note.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.publish(promptKey, version.version, note));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title={`${verb} to version ${version.version}`.replace("Publish to", "Publish")}
      description="This becomes the active version immediately. The next assistant request for this prompt uses it.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="space-y-2">
          <Label htmlFor="publish-note">Change note</Label>
          <Textarea id="publish-note" required maxLength={1000} value={note}
            onChange={(event) => setNote(event.target.value)} />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button disabled={busy || !note.trim()}>{busy ? "Applying…" : `Confirm ${rollback ? "rollback" : "publication"}`}</Button>
        </div>
      </form>
    </Dialog>
  );
}

function CompareVersions({ versions, close }: { versions: Version[]; close: () => void }) {
  const [left, setLeft] = useState(versions[1]?.version);
  const [right, setRight] = useState(versions[0]?.version);
  return (
    <Card>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">Compare versions</h2>
          <Button variant="outline" size="sm" onClick={close}>Close comparison</Button>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          {([
            ["First version", left, setLeft],
            ["Second version", right, setRight],
          ] as const).map(([label, number, change], index) => {
            const display = versions.find((version) => version.version === number);
            return (
              <section key={label} className="min-w-0 space-y-3">
                <Label htmlFor={`compare-version-${index}`}>{label}</Label>
                <select className={selectClass} id={`compare-version-${index}`} value={number}
                  onChange={(event) => change(Number(event.target.value))}>
                  {versions.map((version) => <option key={version.id} value={version.version}>v{version.version} · {version.status}</option>)}
                </select>
                <pre className="min-h-40 rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">{display?.system_prompt}</pre>
              </section>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

function PromptDetails({ prompt, initialVersions, user }: {
  prompt: PromptSummary; initialVersions: Version[]; user: CurrentUser;
}) {
  const [versions, setVersions] = useState(initialVersions);
  const [selection, select] = useState(() => {
    const requested = Number(new URLSearchParams(window.location.search).get("version"));
    return initialVersions.find(({ version }) => version === requested)?.version
      ?? initialVersions.find((value) => value.status === "active")?.version ?? initialVersions[0]?.version;
  });
  const [editor, setEditor] = useState<{ source: Version | null } | null>(null);
  const [publishing, setPublishing] = useState<Version | null>(null);
  const [showCompare, setCompare] = useState(false);
  const [notice, setNotice] = useState("");
  const selected = versions.find(({ version }) => version === selection);
  const canWrite = user.permissions.includes("prompts:write");
  const canPublish = user.permissions.includes("prompts:publish");
  const active = versions.find(({ status }) => status === "active");

  function added(version: Version) {
    setVersions((current) => [version, ...current]);
    select(version.version);
    setEditor(null);
    setNotice(`Version ${version.version} saved as a draft.`);
  }

  function activated(version: Version) {
    setVersions((current) => current.map((entry) => entry.id === version.id ? version :
      entry.status === "active" ? { ...entry, status: "archived" } : entry));
    select(version.version);
    setPublishing(null);
    setNotice(`Version ${version.version} is now active.`);
  }

  return (
    <>
      <Button variant="ghost" size="sm" asChild><a href="/admin/prompts"><ArrowLeft aria-hidden="true" /> All prompts</a></Button>
      <PageHeader section="Prompt registry" title={prompt.name}
        description={prompt.description || "Manage immutable versions of this prompt."}
        actions={canWrite && !editor &&
          <Button onClick={() => { setEditor({ source: null }); setCompare(false); }}>
            <Plus aria-hidden="true" /> New blank draft
          </Button>} />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <code className="rounded border bg-card px-2 py-1 break-all">{prompt.key}</code>
        <span className="text-muted-foreground">{active ? `Active: v${active.version}` : "No active version"}</span>
      </div>
      {notice && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-900">{notice}</p>}
      {editor && <VersionEditor promptKey={prompt.key} source={editor.source} close={() => setEditor(null)} saved={added} />}
      {showCompare && <CompareVersions versions={versions} close={() => setCompare(false)} />}
      <div className="grid gap-4 xl:grid-cols-[minmax(14rem,0.65fr)_minmax(0,1.35fr)]">
        <Card className="gap-4">
          <CardContent>
            <h2 className="text-lg font-semibold">Version history</h2>
            <p className="mt-1 mb-4 text-sm text-muted-foreground">Revisions are listed newest first.</p>
            {versions.length < 1 ? <p className="text-sm text-muted-foreground">No versions yet.</p> : (
              <ul className="space-y-2">
                {versions.map((version) => (
                  <li key={version.id}>
                    <button type="button" aria-pressed={version.version === selection}
                      className={cn("flex w-full items-center justify-between gap-2 rounded-md border px-3 py-2 text-left text-sm font-medium outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring",
                        version.version === selection && "border-primary/40 bg-secondary text-secondary-foreground")}
                      onClick={() => select(version.version)}>
                      Version {version.version} <Status status={version.status} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {versions.length > 1 && !editor && !showCompare && (
              <Button variant="outline" className="mt-4" size="sm" onClick={() => setCompare(true)}>
                <GitCompare aria-hidden="true" /> Compare versions
              </Button>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            {selected ? (
              <>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="flex items-center gap-2 text-lg font-semibold">Version {selected.version} <Status status={selected.status} /></h2>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Saved <time dateTime={selected.created_at}>{formatDate(selected.created_at)}</time>
                      {selected.activated_at && <> · Last activated <time dateTime={selected.activated_at}>{formatDate(selected.activated_at)}</time></>}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {canWrite && !editor && <Button variant="outline" size="sm"
                      onClick={() => { setCompare(false); setEditor({ source: selected }); }}>
                      <CopyPlus aria-hidden="true" /> Copy to draft
                    </Button>}
                    {canPublish && selected.status !== "active" && (
                      <Button size="sm" onClick={() => setPublishing(selected)}>
                        {selected.status === "archived" ? <><RotateCcw aria-hidden="true" /> Roll back</> :
                          <><Send aria-hidden="true" /> Publish version</>}
                      </Button>
                    )}
                  </div>
                </div>
                {selected.change_note && <p className="mt-4 text-sm break-words text-muted-foreground">Draft note: {selected.change_note}</p>}
                <h3 className="mt-5 mb-2 text-sm font-semibold">Business instructions</h3>
                <pre className="rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">{selected.system_prompt}</pre>
              </>
            ) : (
              <div className="space-y-2 text-muted-foreground">
                <FileText className="size-5" aria-hidden="true" />
                <p className="text-sm">Saved drafts and published versions will appear here.</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
      {publishing && <PublishDialog promptKey={prompt.key} version={publishing}
        close={() => setPublishing(null)} saved={activated} />}
    </>
  );
}

export function PromptDetailPage({ promptKey, user }: { promptKey: string; user: CurrentUser }) {
  const load = useCallback(async () => {
    const prompts = await adminApi.prompts();
    const prompt = prompts.find(({ key }) => key === promptKey);
    return prompt ? { prompt, versions: await adminApi.versions(promptKey) } : null;
  }, [promptKey]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <Loading label="Loading prompt history…" />;
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  if (!remote.data) return <PageHeader section="Prompt registry" title="Prompt not found"
    description="This prompt is not in the registry."
    actions={<Button asChild variant="outline"><a href="/admin/prompts">Open prompt registry <ArrowRight aria-hidden="true" /></a></Button>} />;
  return <PromptDetails prompt={remote.data.prompt} initialVersions={remote.data.versions} user={user} />;
}
