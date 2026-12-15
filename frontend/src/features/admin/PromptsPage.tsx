import { ArrowLeft, ArrowRight, CopyPlus, FileText, FlaskConical, GitCompare, Plus, RotateCcw, Send } from "lucide-react";
import { useCallback, useId, useMemo, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill, type Tone } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import { AdminApiError, adminApi, type CurrentUser, type PromptSummary, type Version } from "@/features/admin/api";
import type { KnowledgeStrategy } from "@/features/admin/contracts";
import { diffLines, type DiffLine } from "@/features/admin/prompt-diff";
import { requestedRevision, revisionQuery, selectRevision } from "@/features/admin/revision-selection";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const formatDate = (date: string) => dateFormat.format(new Date(date));
const promptPath = (key: string) => `/admin/prompts/${encodeURIComponent(key)}`;

const statusTone: Record<Version["status"], Tone> = { active: "success", draft: "warning", archived: "neutral" };

function Status({ status }: { status: Version["status"] }) {
  return <StatusPill tone={statusTone[status]} className="capitalize">{status}</StatusPill>;
}

/** Shown where a prompt is activated. It is a fact about this release, not a metric. */
function EvaluationLimits() {
  return (
    <Notice tone="warning" title="Not approved for unrestricted use">
      <p>
        No prompt and model combination has been approved for unrestricted use in this preview. Publish only revisions your
        organisation has reviewed. A successful test shows that the change runs, not that every answer is correct.
      </p>
    </Notice>
  );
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
      <PageHeader section="Manage AI" title="Prompt Management"
        description="Manage the AI instructions each application uses. Copy the active version to a draft, compare the two, test the draft in the Playground and publish when ready. Every version is kept."
        actions={user.permissions.includes("prompts:write") &&
          <Button onClick={() => setCreating(true)}><Plus aria-hidden="true" /> New prompt</Button>} />
      {remote.state === "loading" && <Loading label="Loading prompts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="gap-0 overflow-hidden py-0">
          {remote.data.length ? (
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Prompt registry">
              <table className="w-full min-w-[35rem] text-left text-sm">
                <caption className="sr-only">Prompt registry</caption>
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>{["Prompt", "Active version", "Latest version", "Last change"].map((label) =>
                    <th key={label} scope="col" className="px-4 py-2.5 font-semibold">{label}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {remote.data.map((prompt) => (
                    <tr key={prompt.id} className="transition-colors duration-150 hover:bg-muted/50">
                      <td className="px-4 py-3">
                        <a className="font-semibold text-primary underline-offset-4 hover:underline"
                          href={promptPath(prompt.key)}>{prompt.name}</a>
                        <p className="mt-0.5 text-xs break-all text-muted-foreground">{prompt.key}</p>
                      </td>
                      <td className="px-4 py-3">
                        {prompt.active_version === null ? <span className="text-muted-foreground">Not published</span>
                          : <StatusPill tone="success">v{prompt.active_version} active</StatusPill>}
                      </td>
                      <td className="px-4 py-3">{prompt.latest_version === null ? "—" : `v${prompt.latest_version}`}</td>
                      <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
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

/** Behaviour-only instructions for knowledge-bound versions: the policy facts come from the knowledge base. */
const GROUNDED_TEMPLATE = `You are the policy assistant for colleagues' travel, expense, purchasing and workplace policy questions.

How to answer:
- Answer only from the reference excerpts supplied with each question.
- Give the specific limit, condition or exception that applies, in plain language.
- If a question depends on details you do not have, give the rule for each case or ask one short clarifying question.
- You cannot book travel, submit or approve claims, or look up anyone's records. If asked, say so and explain what the policy says the person should do.
- Keep answers short: at most four sentences or a short list.`;

function VersionEditor({ promptKey, source, close, saved }: {
  promptKey: string; source: Version | null; close: () => void; saved: (version: Version) => void;
}) {
  const [text, setText] = useState(source?.system_prompt ?? "");
  const [note, setNote] = useState("");
  const [baseKey, setBaseKey] = useState(source?.knowledge?.base_key ?? "");
  const [strategy, setStrategy] = useState<KnowledgeStrategy>(source?.knowledge?.strategy ?? "retrieval");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const bases = useRemote(adminApi.knowledgeBases);
  const knowledgeOptions = bases.remote.state === "ready" ? bases.remote.data : [];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.createVersion(promptKey, text, note, source?.version ?? null,
        baseKey ? { base_key: baseKey, strategy } : null));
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
        <p className="mt-1 mb-5 text-sm text-muted-foreground">Once saved, this version cannot be edited. A draft is not used by the application until it is published.</p>
        <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
          {error !== null && <Problem error={error} />}
          <div className="space-y-2">
            <Label htmlFor="system-prompt">Business instructions</Label>
            <Textarea id="system-prompt" className="min-h-48 font-mono leading-6" value={text}
              onChange={(event) => setText(event.target.value)} maxLength={12000} required />
            <p className="text-xs text-muted-foreground">Describe business behaviour here. Application permissions, tools and data handling are not controlled by this text.</p>
          </div>
          <fieldset className="space-y-3 rounded-md border p-3">
            <legend className="px-1 text-sm font-medium">Knowledge base</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="draft-knowledge">Answer from</Label>
                <select id="draft-knowledge" className={selectClass} value={baseKey} onChange={(event) => setBaseKey(event.target.value)}>
                  <option value="">No knowledge base (facts in these instructions)</option>
                  {knowledgeOptions.map((base) => (
                    <option key={base.id} value={base.key}>{base.name}{base.published_revision === null ? " (not published yet)" : ""}</option>
                  ))}
                </select>
              </div>
              {baseKey && (
                <div className="space-y-1.5">
                  <Label htmlFor="draft-strategy">How documents are used</Label>
                  <select id="draft-strategy" className={selectClass} value={strategy}
                    onChange={(event) => setStrategy(event.target.value === "full_context" ? "full_context" : "retrieval")}>
                    <option value="retrieval">Retrieve the most relevant sections</option>
                    <option value="full_context">Include every section (small knowledge bases)</option>
                  </select>
                </div>
              )}
            </div>
            {baseKey ? (
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>Policy facts come from the published knowledge revision. Keep only answering behaviour in the instructions.</span>
                <Button type="button" variant="outline" size="sm" onClick={() => setText(GROUNDED_TEMPLATE)}>Use grounded instructions</Button>
              </div>
            ) : <p className="text-xs text-muted-foreground">Optional. Bind a knowledge base so policy owners can change facts without editing these instructions.</p>}
            {bases.remote.state === "error" && <p className="text-xs text-muted-foreground">Knowledge bases could not be listed; this version can still be saved without one.</p>}
          </fieldset>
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

function PublishDialog({ promptKey, version, active, close, saved, reload }: {
  promptKey: string; version: Version; active: Version | undefined; close: () => void; saved: (version: Version) => void; reload: () => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const rollback = version.status === "archived";
  const stale = error instanceof AdminApiError && error.code === "prompt_active_changed";
  const verb = rollback ? "Roll back" : "Publish";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!note.trim() || busy || stale) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.publish(promptKey, version.version, note, active?.id ?? null));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title={`${verb} to version ${version.version}`.replace("Publish to", "Publish")}
      description="This becomes the active version immediately. The next execution of this prompt uses it, with no restart or redeployment.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="rounded-md border bg-muted/60 p-3 text-sm">
          <p className="font-medium">
            {active ? `Version ${version.version} will replace version ${active.version} as the active version.`
              : `Version ${version.version} will become the first active version.`}
          </p>
          <p className="mt-1 text-muted-foreground">There is no staged rollout. {active ? `Version ${active.version} stays in the history and can be rolled back to.` : ""}</p>
        </div>
        <EvaluationLimits />
        <div className="space-y-2">
          <Label htmlFor="publish-note">Change note</Label>
          <Textarea id="publish-note" required maxLength={1000} value={note} aria-describedby="publish-note-help"
            onChange={(event) => setNote(event.target.value)} />
          <p id="publish-note-help" className="text-xs text-muted-foreground">Recorded as plain text in the audit history. Do not include confidential information.</p>
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          {stale ? <Button type="button" onClick={reload}>Reload prompt history</Button>
            : <Button disabled={busy || !note.trim()}>{busy ? "Applying…" : `Confirm ${rollback ? "rollback" : "publication"}`}</Button>}
        </div>
      </form>
    </Dialog>
  );
}

function DiffBlock({ lines, side }: { lines: DiffLine[]; side: "left" | "right" }) {
  return (
    <ol tabIndex={0} aria-label={`Prompt text, ${side} column`}
      className="max-h-[30rem] overflow-auto rounded-md border bg-muted/50 py-2 font-mono text-[0.8125rem] leading-6">
      {lines.map((line, index) => (
        <li key={index} className={cn("flex gap-2 px-3", line.changed && "bg-warning-soft")}>
          <span aria-hidden="true" className="w-3 shrink-0 text-muted-foreground select-none">{line.changed ? (side === "left" ? "−" : "+") : ""}</span>
          {line.changed && <span className="sr-only">Only in this version: </span>}
          <span className="min-w-0 break-words whitespace-pre-wrap">{line.text || " "}</span>
        </li>
      ))}
    </ol>
  );
}

function CompareVersions({ versions, initial, close }: {
  versions: Version[]; initial: [number | undefined, number | undefined]; close: () => void;
}) {
  const [left, setLeft] = useState(initial[0]);
  const [right, setRight] = useState(initial[1]);
  const first = versions.find((version) => version.version === left);
  const second = versions.find((version) => version.version === right);
  const diff = useMemo(() => first && second ? diffLines(first.system_prompt, second.system_prompt) : null, [first, second]);
  const id = useId();
  return (
    <Card>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">Compare versions</h2>
          <Button variant="outline" size="sm" onClick={close}>Close comparison</Button>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          {([
            ["First version", left, setLeft, first, diff?.left, "left"],
            ["Second version", right, setRight, second, diff?.right, "right"],
          ] as const).map(([label, number, change, display, lines, side], index) => (
            <section key={label} className="min-w-0 space-y-3">
              <Label htmlFor={`${id}-compare-${index}`}>{label}</Label>
              <select className={selectClass} id={`${id}-compare-${index}`} value={number}
                onChange={(event) => change(Number(event.target.value))}>
                {versions.map((version) => <option key={version.id} value={version.version}>v{version.version} · {version.status}</option>)}
              </select>
              {display && lines ? <DiffBlock lines={lines} side={side} />
                : <p className="text-sm text-muted-foreground">Choose a version.</p>}
            </section>
          ))}
        </div>
        {diff && (
          <p className="text-sm text-muted-foreground">
            {diff.removed === 0 && diff.added === 0 ? "These two versions have identical text."
              : `Lines only in the first version: ${diff.removed}. Lines only in the second version: ${diff.added}. Changed lines are marked − and +.`}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function selectionHint(version: Version, active: Version | undefined): string {
  if (version.status === "active") return "The application currently uses this version.";
  if (version.status === "draft") {
    return `Draft: saved, but not used by the application${active ? ` (it uses v${active.version})` : ""}. Testing it in the Playground does not publish it or change the active version.`;
  }
  return `Archived: it was active earlier${active ? ` and the application now uses v${active.version}` : ""}. It can be restored with a note.`;
}

function PromptDetails({ prompt, initialVersions, user, reload, refreshed }: {
  prompt: PromptSummary; initialVersions: Version[]; user: CurrentUser; reload: () => void; refreshed: boolean;
}) {
  const [versions, setVersions] = useState(initialVersions);
  const [selection, setSelection] = useState(() => requestedRevision(window.location.search));
  const [editor, setEditor] = useState<{ source: Version | null } | null>(null);
  const [publishing, setPublishing] = useState<{ version: Version; active: Version | undefined } | null>(null);
  const [compare, setCompare] = useState<[number | undefined, number | undefined] | null>(null);
  const [notice, setNotice] = useState("");
  const canWrite = user.permissions.includes("prompts:write");
  const canPublish = user.permissions.includes("prompts:publish");
  const canTest = user.permissions.includes("playground:run");
  const active = versions.find(({ status }) => status === "active");
  const selected = selectRevision(versions, selection, active ?? versions[0]);
  const ownDraft = selected?.status === "draft" && selected.created_by === user.id;

  function select(version: Version) {
    setSelection({ version: String(version.version), id: version.id });
    window.history.replaceState(null, "", `${promptPath(prompt.key)}${revisionQuery(version.version, version.id)}`);
  }

  function added(version: Version) {
    setVersions((current) => [version, ...current]);
    select(version);
    setEditor(null);
    setNotice(`Version ${version.version} saved as a draft.`);
  }

  function activated(version: Version) {
    setVersions((current) => current.map((entry) => entry.id === version.id ? version :
      entry.status === "active" ? { ...entry, status: "archived" } : entry));
    select(version);
    setPublishing(null);
    setNotice(`Version ${version.version} is now active.`);
  }

  function testInPlayground(version: Version) {
    window.location.assign(`/admin/playground?prompt=${encodeURIComponent(prompt.key)}&version=${version.version}`);
  }

  return (
    <>
      <Button variant="ghost" size="sm" className="-ml-2 w-fit" asChild><a href="/admin/prompts"><ArrowLeft aria-hidden="true" /> All prompts</a></Button>
      <PageHeader section="Prompt Management" title={prompt.name}
        description={prompt.description || "Manage immutable versions of this prompt."}
        actions={canWrite && !editor &&
          <Button onClick={() => { setEditor({ source: null }); setCompare(null); }}>
            <Plus aria-hidden="true" /> New blank draft
          </Button>} />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <code className="rounded border bg-card px-2 py-1 break-all">{prompt.key}</code>
        <span className="text-muted-foreground">{active ? `Active: v${active.version}` : "No active version"}</span>
      </div>
      {refreshed && <Notice tone="info">History reloaded. {active ? `Version ${active.version} is now active.` : "There is no active version."} Review it before confirming again.</Notice>}
      {notice && <p role="status" className="rounded-md border border-success-border bg-success-soft p-3 text-sm font-medium text-success">{notice}</p>}
      {editor && <VersionEditor promptKey={prompt.key} source={editor.source} close={() => setEditor(null)} saved={added} />}
      {compare && <CompareVersions versions={versions} initial={compare} close={() => setCompare(null)} />}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <Card className="gap-4">
          <CardContent>
            <h2 className="text-base font-semibold">Version history</h2>
            <p className="mt-0.5 mb-3 text-xs text-muted-foreground">Newest first. The highlighted row is the one shown on the right.</p>
            {versions.length < 1 ? <p className="text-sm text-muted-foreground">No versions yet.</p> : (
              <ul className="space-y-1.5">
                {versions.map((version) => {
                  const isSelected = version.id === selected?.id;
                  const base = `version-${version.id}`;
                  return (
                    <li key={version.id}>
                      <button type="button" aria-pressed={isSelected} aria-labelledby={`${base}-title`} aria-describedby={`${base}-meta`}
                        className={cn("relative flex w-full flex-col gap-0.5 rounded-md border px-3 py-2 text-left transition-colors duration-150 before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-primary before:transition-opacity before:duration-150 hover:bg-muted",
                          isSelected ? "border-primary/40 bg-secondary before:opacity-100" : "border-transparent before:opacity-0")}
                        onClick={() => select(version)}>
                        <span id={`${base}-title`} className="flex items-center justify-between gap-2 text-sm font-medium">
                          Version {version.version} <Status status={version.status} />
                        </span>
                        <span id={`${base}-meta`} className="line-clamp-2 text-xs text-muted-foreground">
                          {version.change_note || "No note"} · {formatDate(version.created_at)}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            {versions.length > 1 && !editor && !compare && (
              <Button variant="outline" className="mt-4" size="sm"
                onClick={() => setCompare([versions[1]?.version, versions[0]?.version])}>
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
                  <div className="min-w-0">
                    <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">Selected version</p>
                    <h2 className="mt-1 flex flex-wrap items-center gap-2 text-lg font-semibold">Version {selected.version} <Status status={selected.status} /></h2>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Saved <time dateTime={selected.created_at}>{formatDate(selected.created_at)}</time>
                      {selected.created_by === user.id && " by you"}
                      {selected.activated_at && <> · Last activated <time dateTime={selected.activated_at}>{formatDate(selected.activated_at)}</time></>}
                    </p>
                  </div>
                  {active && selected.status !== "active" &&
                    <StatusPill tone="success">In use: v{active.version}</StatusPill>}
                </div>
                <p className="mt-3 text-sm text-muted-foreground">{selectionHint(selected, active)}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {canTest && <Button size="sm" onClick={() => testInPlayground(selected)}>
                    <FlaskConical aria-hidden="true" /> Test in Playground
                  </Button>}
                  {active && selected.status !== "active" && versions.length > 1 && !editor && (
                    <Button variant="outline" size="sm" onClick={() => setCompare([active.version, selected.version])}>
                      <GitCompare aria-hidden="true" /> Compare with active
                    </Button>
                  )}
                  {canWrite && !editor && <Button variant="outline" size="sm"
                    onClick={() => { setCompare(null); setEditor({ source: selected }); }}>
                    <CopyPlus aria-hidden="true" /> Copy to draft
                  </Button>}
                  {canPublish && selected.status !== "active" && !ownDraft && (
                    <Button variant={canTest ? "outline" : "default"} size="sm" onClick={() => setPublishing({ version: selected, active })}>
                      {selected.status === "archived" ? <><RotateCcw aria-hidden="true" /> Roll back</> :
                        <><Send aria-hidden="true" /> Publish version</>}
                    </Button>
                  )}
                </div>
                {canPublish && ownDraft && (
                  <Notice tone="info" title="Needs a second reviewer" className="mt-4">
                    <p>You wrote this draft, so you can't publish it. Ask another prompt manager or an administrator to review and publish it.</p>
                  </Notice>
                )}
                {selected.change_note && <p className="mt-4 text-sm break-words text-muted-foreground">Draft note: {selected.change_note}</p>}
                <div className="mt-4 rounded-md border bg-muted/60 p-3 text-sm">
                  {selected.knowledge ? (
                    <p>
                      Answers from knowledge base{" "}
                      {selected.knowledge.base_key
                        ? <a className="font-medium text-primary underline underline-offset-4" href={`/admin/knowledge/${encodeURIComponent(selected.knowledge.base_key)}`}>{selected.knowledge.base_key}</a>
                        : <code>{selected.knowledge.base_id}</code>}
                      {" "}· {selected.knowledge.strategy === "retrieval" ? "retrieves the most relevant sections" : "includes every section"}. Changing the published knowledge changes answers without a new prompt version.
                    </p>
                  ) : <p className="text-muted-foreground">No knowledge base. Any policy facts are in the instructions below.</p>}
                </div>
                <h3 className="mt-5 mb-2 text-sm font-semibold">Business instructions</h3>
                <pre tabIndex={0} aria-label="Saved prompt text"
                  className="max-h-[34rem] overflow-auto rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">{selected.system_prompt}</pre>
              </>
            ) : (
              <div className="space-y-2 text-muted-foreground">
                <FileText className="size-5" aria-hidden="true" />
                {selection ? <p role="status" className="text-sm">The requested prompt revision is missing or does not match this registry. No revision was selected.</p>
                  : <p className="text-sm">Saved drafts and published versions will appear here.</p>}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
      {publishing && <PublishDialog promptKey={prompt.key} version={publishing.version} active={publishing.active}
        close={() => setPublishing(null)} saved={activated} reload={reload} />}
    </>
  );
}

export function PromptDetailPage({ promptKey, user }: { promptKey: string; user: CurrentUser }) {
  const [refreshed, setRefreshed] = useState(false);
  const load = useCallback(async () => {
    const prompts = await adminApi.prompts();
    const prompt = prompts.find(({ key }) => key === promptKey);
    return prompt ? { prompt, versions: await adminApi.versions(promptKey) } : null;
  }, [promptKey]);
  const { remote, retry } = useRemote(load);
  if (remote.state === "loading") return <Loading label="Loading prompt history…" />;
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  if (!remote.data) return <PageHeader section="Prompt Management" title="Prompt not found"
    description="This prompt is not in the registry."
    actions={<Button asChild variant="outline"><a href="/admin/prompts">Open Prompt Management <ArrowRight aria-hidden="true" /></a></Button>} />;
  return <PromptDetails prompt={remote.data.prompt} initialVersions={remote.data.versions} user={user} refreshed={refreshed}
    reload={() => { setRefreshed(true); retry(); }} />;
}
