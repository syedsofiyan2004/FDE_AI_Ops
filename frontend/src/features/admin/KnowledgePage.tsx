import {
  ArrowLeft, ArrowRight, BookOpenText, CheckCircle2, FileText, FlaskConical, History, Plus, RotateCcw, Send,
  ShieldX, Upload, XCircle,
} from "lucide-react";
import { useCallback, useEffect, useId, useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill, type Tone } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import {
  AdminApiError, adminApi, type CurrentUser, type DocumentVersion, type KnowledgeBaseSummary, type KnowledgeDocument,
  type RevisionDetail, type RevisionSummary, type UploadDocument,
} from "@/features/admin/api";
import type { DocumentMediaType, RevisionStatus } from "@/features/admin/contracts";
import { tracePath } from "@/features/admin/trace-format";
import { Facts, Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const MAX_BYTES = 196_608;
const KEY = /^[a-z0-9][a-z0-9-]*[a-z0-9]$/;
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const formatDate = (value: string) => dateFormat.format(new Date(value));
const basePath = (key: string) => `/admin/knowledge/${encodeURIComponent(key)}`;

const statusTone: Record<RevisionStatus, Tone> = {
  draft: "warning", in_review: "info", approved: "info", published: "success", superseded: "neutral",
  rejected: "danger", withdrawn: "neutral",
};
const statusLabel: Record<RevisionStatus, string> = {
  draft: "Draft", in_review: "In review", approved: "Approved", published: "Published", superseded: "Superseded",
  rejected: "Rejected", withdrawn: "Withdrawn",
};
const stateTone: Record<DocumentVersion["state"], Tone> = { processing: "info", ready: "success", failed: "danger" };
const stateLabel: Record<DocumentVersion["state"], string> = { processing: "Processing", ready: "Ready", failed: "Failed" };
const reasonLabel: Record<string, string> = {
  created: "Created the revision", edited_membership: "Changed documents", authored_document: "Authored a changed document",
  submitted: "Submitted for review",
};
const findingLabel: Record<string, string> = {
  instruction_like: "Instruction-like text", possible_personal_data: "Possible personal data", urls: "Web addresses",
  duplicate_section_refs: "Repeated section references",
};
const mediaTypes: Record<string, DocumentMediaType> = {
  md: "text/markdown", markdown: "text/markdown", txt: "text/plain", pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
};

function RevisionStatusPill({ status }: { status: RevisionStatus }) {
  return <StatusPill tone={statusTone[status]}>{statusLabel[status]}</StatusPill>;
}

function DocumentStatePill({ version }: { version: DocumentVersion }) {
  if (version.revoked) return <StatusPill tone="danger">Revoked</StatusPill>;
  return <StatusPill tone={stateTone[version.state]}>{stateLabel[version.state]}</StatusPill>;
}

function slug(name: string): string {
  return name.toLowerCase().replace(/\.[a-z0-9]+$/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 100);
}

function readQuery(): { view: "revisions" | "documents"; revision: number | null; document: string | null; version: number | null } {
  const params = new URLSearchParams(window.location.search);
  const number = (name: string) => {
    const value = Number(params.get(name));
    return Number.isInteger(value) && value > 0 ? value : null;
  };
  const document = params.get("document");
  return {
    view: params.get("view") === "documents" ? "documents" : "revisions",
    revision: number("revision"),
    document: document && KEY.test(document) ? document : null,
    version: number("version"),
  };
}

function writeQuery(key: string, query: Record<string, string | number | null>): void {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) if (value !== null && value !== "") params.set(name, String(value));
  const search = params.toString();
  window.history.replaceState(null, "", `${basePath(key)}${search ? `?${search}` : ""}`);
}

async function toBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let index = 0; index < bytes.length; index += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(index, index + 0x8000));
  }
  return window.btoa(binary);
}

function CreateBaseDialog({ close }: { close: () => void }) {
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
      const created = await adminApi.createKnowledgeBase({ key, name, description });
      window.location.assign(basePath(created.key));
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }} title="Create knowledge base"
      description="A knowledge base holds versioned business documents. Nothing is used by an assistant until a revision is independently approved and published.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="space-y-2">
          <Label htmlFor="kb-name">Name</Label>
          <Input id="kb-name" required maxLength={200} value={name}
            onChange={(event) => { setName(event.target.value); if (!key) setKey(slug(event.target.value)); }} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="kb-key">Key</Label>
          <Input id="kb-key" required maxLength={100} pattern="[a-z0-9][a-z0-9\-]*[a-z0-9]" value={key}
            aria-describedby="kb-key-help" onChange={(event) => setKey(event.target.value)} />
          <p id="kb-key-help" className="text-xs text-muted-foreground">Lowercase letters, digits and hyphens. Prompts refer to the knowledge base by this key.</p>
        </div>
        <div className="space-y-2">
          <Label htmlFor="kb-description">Description <span className="text-muted-foreground">(optional)</span></Label>
          <Textarea id="kb-description" maxLength={1000} value={description} onChange={(event) => setDescription(event.target.value)} />
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button disabled={busy || !name.trim() || !KEY.test(key)}>{busy ? "Creating…" : "Create knowledge base"}</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function KnowledgeListPage({ user }: { user: CurrentUser }) {
  const { remote, retry } = useRemote(adminApi.knowledgeBases);
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader section="Manage AI" title="Knowledge Base"
        description="Upload and version the business documents assistants answer from. Each revision is reviewed and published by someone who did not change it, and earlier revisions can be restored."
        actions={user.permissions.includes("knowledge:write") &&
          <Button onClick={() => setCreating(true)}><Plus aria-hidden="true" /> New knowledge base</Button>} />
      {remote.state === "loading" && <Loading label="Loading knowledge bases…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="gap-0 overflow-hidden py-0">
          {remote.data.length ? (
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Knowledge bases">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <caption className="sr-only">Knowledge bases</caption>
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>{["Knowledge base", "Published revision", "Documents", "Awaiting review", "Last change"].map((label) =>
                    <th key={label} scope="col" className="px-4 py-2.5 font-semibold">{label}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {remote.data.map((base) => (
                    <tr key={base.id} className="transition-colors duration-150 hover:bg-muted/50">
                      <td className="px-4 py-3">
                        <a className="font-semibold text-primary underline-offset-4 hover:underline" href={basePath(base.key)}>{base.name}</a>
                        <p className="mt-0.5 text-xs break-all text-muted-foreground">{base.key}</p>
                      </td>
                      <td className="px-4 py-3">
                        {base.published_revision === null ? <span className="text-muted-foreground">Not published</span>
                          : <StatusPill tone="success">Revision {base.published_revision}</StatusPill>}
                        {base.revoked_in_published > 0 && <p className="mt-1 text-xs text-destructive">Contains revoked content</p>}
                      </td>
                      <td className="px-4 py-3">{base.documents}</td>
                      <td className="px-4 py-3">{base.awaiting_review || "—"}</td>
                      <td className="px-4 py-3 whitespace-nowrap text-muted-foreground"><time dateTime={base.updated_at}>{formatDate(base.updated_at)}</time></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <CardContent className="py-8 text-sm text-muted-foreground">No knowledge bases have been created.</CardContent>}
        </Card>
      )}
      {creating && <CreateBaseDialog close={() => setCreating(false)} />}
    </>
  );
}

function UploadDialog({ base, documents, close, uploaded }: {
  base: KnowledgeBaseSummary; documents: KnowledgeDocument[]; close: () => void; uploaded: (version: DocumentVersion) => void;
}) {
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [documentKey, setDocumentKey] = useState("");
  const [title, setTitle] = useState("");
  const [effective, setEffective] = useState(new Date().toISOString().slice(0, 10));
  const [review, setReview] = useState("");
  const [precedence, setPrecedence] = useState("100");
  const [note, setNote] = useState("");
  const [synthetic, setSynthetic] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const extension = file?.name.split(".").pop()?.toLowerCase() ?? "";
  const mediaType = mediaTypes[extension];
  const tooLarge = file !== null && file.size > MAX_BYTES;
  const existing = documents.find((entry) => entry.document_key === documentKey);

  function choose(chosen: File | null) {
    setFile(chosen);
    if (chosen && !documentKey) setDocumentKey(slug(chosen.name));
    if (chosen && !title) setTitle(chosen.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " "));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !file || !mediaType || tooLarge || !synthetic) return;
    setBusy(true);
    setError(null);
    try {
      const text = mediaType === "text/markdown" || mediaType === "text/plain";
      const data: UploadDocument = {
        document_key: documentKey, title, media_type: mediaType, classification: "synthetic",
        effective_from: effective, review_due: review || null, precedence: Number(precedence), change_note: note,
        ...(text ? { content: await file.text() } : { content_base64: await toBase64(file) }),
      };
      uploaded(await adminApi.uploadDocument(base.key, data));
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  }

  return (
    <Dialog open wide onOpenChange={(open) => { if (!open && !busy) close(); }} title="Upload document"
      description="The file is read in your browser, checked and split into sections on the server, then indexed by the local embedding model. Uploading never changes what assistants use.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        <div className="space-y-2">
          <Label htmlFor={`${id}-file`}>File</Label>
          <Input id={`${id}-file`} type="file" accept=".md,.markdown,.txt,.pdf,.docx" required aria-describedby={`${id}-file-help`}
            onChange={(event) => choose(event.target.files?.[0] ?? null)} />
          <p id={`${id}-file-help`} className="text-xs text-muted-foreground">Markdown, plain text, PDF or Word (.docx), up to 192 KiB. Markdown headings become sections.</p>
          {file && !mediaType && <p className="text-sm text-destructive">This file type is not supported.</p>}
          {tooLarge && <p className="text-sm text-destructive">This file is larger than 192 KiB.</p>}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor={`${id}-key`}>Document key</Label>
            <Input id={`${id}-key`} required maxLength={100} list={`${id}-keys`} value={documentKey}
              pattern="[a-z0-9][a-z0-9\-]*[a-z0-9]" onChange={(event) => setDocumentKey(event.target.value)} />
            <datalist id={`${id}-keys`}>{documents.map((entry) => <option key={entry.id} value={entry.document_key} />)}</datalist>
            <p className="text-xs text-muted-foreground">{existing ? `Adds version ${existing.latest.version + 1} of an existing document.` : "Creates a new document."}</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-title`}>Title</Label>
            <Input id={`${id}-title`} required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-effective`}>Effective from</Label>
            <Input id={`${id}-effective`} type="date" required value={effective} onChange={(event) => setEffective(event.target.value)} />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-review`}>Review by <span className="text-muted-foreground">(optional)</span></Label>
            <Input id={`${id}-review`} type="date" min={effective} value={review} onChange={(event) => setReview(event.target.value)} />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-precedence`}>Precedence</Label>
            <Input id={`${id}-precedence`} type="number" min={1} max={1000} required value={precedence}
              aria-describedby={`${id}-precedence-help`} onChange={(event) => setPrecedence(event.target.value)} />
            <p id={`${id}-precedence-help`} className="text-xs text-muted-foreground">Where documents conflict, the higher number prevails.</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-note`}>Change note <span className="text-muted-foreground">(optional)</span></Label>
            <Input id={`${id}-note`} maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} />
          </div>
        </div>
        <label className="flex items-start gap-2 rounded-md border bg-muted/60 p-3 text-sm">
          <input type="checkbox" className="mt-1" checked={synthetic} required onChange={(event) => setSynthetic(event.target.checked)} />
          <span>This document contains synthetic or approved test content only, with no personal, confidential or customer data. This preview stores synthetic documents only.</span>
        </label>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button disabled={busy || !file || !mediaType || tooLarge || !synthetic || !KEY.test(documentKey) || !title.trim()}>
            <Upload aria-hidden="true" /> {busy ? "Uploading…" : "Upload"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function Findings({ findings }: { findings: Record<string, { count: number; lines?: number[] }> }) {
  const entries = Object.entries(findings);
  if (!entries.length) return <p className="text-sm text-muted-foreground">No reviewer findings.</p>;
  return (
    <ul className="space-y-1 text-sm">
      {entries.map(([code, finding]) => (
        <li key={code} className="flex flex-wrap gap-x-2">
          <span className="font-medium">{findingLabel[code] ?? code}</span>
          <span className="text-muted-foreground">{finding.count} {finding.count === 1 ? "occurrence" : "occurrences"}{finding.lines?.length ? ` · lines ${finding.lines.join(", ")}` : ""}</span>
        </li>
      ))}
    </ul>
  );
}

function NoteDialog({ title, description, confirm, children, run, close, danger = false, done }: {
  title: string; description: string; confirm: string; children?: ReactNode; danger?: boolean;
  run: (note: string) => Promise<unknown>; close: () => void; done: () => void;
}) {
  const id = useId();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !note.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await run(note.trim());
      done();
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  }
  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }} title={title} description={description}>
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        {children}
        <div className="space-y-2">
          <Label htmlFor={`${id}-note`}>Change note</Label>
          <Textarea id={`${id}-note`} required maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)}
            aria-describedby={`${id}-note-help`} />
          <p id={`${id}-note-help`} className="text-xs text-muted-foreground">Recorded in the audit history as plain text. Do not include confidential information.</p>
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button variant={danger ? "destructive" : "default"} disabled={busy || !note.trim()}>{busy ? "Applying…" : confirm}</Button>
        </div>
      </form>
    </Dialog>
  );
}

function ReviewDialog({ base, revision, approve, close, done }: {
  base: KnowledgeBaseSummary; revision: RevisionDetail; approve: boolean; close: () => void; done: () => void;
}) {
  const id = useId();
  const [evidence, setEvidence] = useState("");
  const ids = evidence.split(/[\s,]+/).filter(Boolean);
  const invalid = ids.some((value) => !/^[0-9a-f]{32}$/.test(value)) || ids.length > 10;
  return (
    <NoteDialog title={approve ? `Approve revision ${revision.version}` : `Reject revision ${revision.version}`}
      description={approve ? "Approval records that you reviewed exactly this content. A publisher can then make it live." : "Rejection ends this revision. The author can create a new revision with changes."}
      confirm={approve ? "Approve revision" : "Reject revision"} danger={!approve} close={close} done={done}
      run={(note) => {
        if (invalid) return Promise.reject(new AdminApiError("Reference IDs have 32 characters (0 to 9 and a to f), at most ten.", 0, null));
        return adminApi.reviewRevision(base.key, revision.version, approve, revision.manifest_sha256 ?? "", note, ids);
      }}>
      <p className="rounded-md border bg-muted/60 p-3 text-xs break-all text-muted-foreground">Content fingerprint <code>{revision.manifest_sha256}</code></p>
      {approve && (
        <div className="space-y-2">
          <Label htmlFor={`${id}-evidence`}>Playground reference IDs <span className="text-muted-foreground">(optional)</span></Label>
          <Input id={`${id}-evidence`} value={evidence} onChange={(event) => setEvidence(event.target.value)} aria-describedby={`${id}-evidence-help`} />
          <p id={`${id}-evidence-help`} className={cn("text-xs", invalid ? "text-destructive" : "text-muted-foreground")}>Tests you ran against this revision, separated by spaces. At most ten.</p>
        </div>
      )}
    </NoteDialog>
  );
}

function SubmitDialog({ base, revision, close, done }: {
  base: KnowledgeBaseSummary; revision: RevisionDetail; close: () => void; done: () => void;
}) {
  const instructionLike = revision.members.some((member) => "instruction_like" in member.findings);
  const duplicates = revision.duplicate_section_refs.length > 0;
  const [acknowledged, setAcknowledged] = useState(false);
  const needsAcknowledgement = instructionLike || duplicates;
  return (
    <NoteDialog title={`Submit revision ${revision.version} for review`} confirm="Submit for review" close={close} done={done}
      description="The document set is frozen. Everyone who changed it is recorded as a contributor and cannot approve or publish it."
      run={(note) => {
        if (needsAcknowledgement && !acknowledged) return Promise.reject(new AdminApiError("Acknowledge the findings before submitting.", 0, null));
        return adminApi.submitRevision(base.key, revision.version, note, [
          ...(duplicates ? ["duplicate_section_refs"] : []), ...(instructionLike ? ["instruction_like"] : []),
        ]);
      }}>
      {!revision.embedding_complete && <Notice tone="warning"><p>Some documents are still being indexed. Wait until every document is Ready.</p></Notice>}
      {needsAcknowledgement && (
        <label className="flex items-start gap-2 rounded-md border border-warning-border bg-warning-soft p-3 text-sm">
          <input type="checkbox" className="mt-1" checked={acknowledged} onChange={(event) => setAcknowledged(event.target.checked)} />
          <span>
            I have reviewed the findings:{duplicates && ` section references ${revision.duplicate_section_refs.join(", ")} appear in more than one document, and only the higher-precedence document's text will be used for them`}
            {duplicates && instructionLike && ";"}{instructionLike && " a document contains instruction-like text"}.
          </span>
        </label>
      )}
    </NoteDialog>
  );
}

function MemberEditor({ base, revision, documents, changed }: {
  base: KnowledgeBaseSummary; revision: RevisionDetail; documents: KnowledgeDocument[]; changed: () => void;
}) {
  const id = useId();
  const [documentKey, setDocumentKey] = useState("");
  const [picked, setPicked] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const loadVersions = useCallback(
    () => documentKey ? adminApi.documentVersions(base.key, documentKey) : Promise.resolve<DocumentVersion[]>([]),
    [base.key, documentKey],
  );
  const { remote } = useRemote(loadVersions);
  const versions = remote.state === "ready"
    ? remote.data.filter((entry) => entry.document_key === documentKey && entry.state === "ready" && !entry.revoked) : [];
  const version = versions.some((entry) => String(entry.version) === picked) ? picked : String(versions[0]?.version ?? "");

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!documentKey || !version || busy) return;
    setBusy(true);
    setError(null);
    try {
      await adminApi.setMember(base.key, revision.version, documentKey, Number(version));
      changed();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="space-y-3 rounded-md border bg-muted/40 p-3" onSubmit={(event) => { void add(event); }}>
      <p className="text-sm font-medium">Add or replace a document</p>
      {error !== null && <Problem error={error} />}
      {remote.state === "error" && <Problem error={remote.error} />}
      <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] sm:items-end">
        <div className="space-y-1.5">
          <Label htmlFor={`${id}-doc`}>Document</Label>
          <select id={`${id}-doc`} className={selectClass} value={documentKey} onChange={(event) => setDocumentKey(event.target.value)}>
            <option value="">Select a document</option>
            {documents.map((entry) => <option key={entry.id} value={entry.document_key}>{entry.latest.title} ({entry.document_key})</option>)}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`${id}-version`}>Version</Label>
          <select id={`${id}-version`} className={selectClass} value={version} disabled={!versions.length} onChange={(event) => setPicked(event.target.value)}>
            {!versions.length && <option value="">No ready versions</option>}
            {versions.map((entry) => <option key={entry.id} value={entry.version}>Version {entry.version} · effective {entry.effective_from}</option>)}
          </select>
        </div>
        <Button disabled={busy || !documentKey || !version}>{busy ? "Saving…" : "Use this version"}</Button>
      </div>
      <p className="text-xs text-muted-foreground">Only processed, unrevoked versions can be used. A revision holds one version of each document.</p>
    </form>
  );
}

function RevisionPanel({ base, summary, user, documents, reload }: {
  base: KnowledgeBaseSummary; summary: RevisionSummary; user: CurrentUser; documents: KnowledgeDocument[]; reload: () => void;
}) {
  const load = useCallback(() => adminApi.revision(base.key, summary.version), [base.key, summary.version]);
  const { remote, retry: retryRevision, reload: retry } = useRemote(load);
  const [dialog, setDialog] = useState<"submit" | "approve" | "reject" | "publish" | "restore" | "withdraw" | null>(null);
  const [notice, setNotice] = useState("");
  if (remote.state === "error") return <Problem error={remote.error} retry={retryRevision} />;
  if (remote.state === "loading") return <Loading label="Loading revision…" />;
  const revision = remote.data;
  const can = (permission: Parameters<typeof user.permissions.includes>[0]) => user.permissions.includes(permission);
  const contributor = revision.contributors.some((entry) => entry.user_id === user.id);
  const finished = (message: string) => { setDialog(null); setNotice(message); retry(); reload(); };
  const stale = revision.members.filter((member) => member.revoked);
  const canTest = can("playground:run");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">Selected revision</p>
          <h2 className="mt-1 flex flex-wrap items-center gap-2 text-lg font-semibold">Revision {revision.version} <RevisionStatusPill status={revision.status} /></h2>
          <p className="mt-1 text-xs text-muted-foreground">
            Created <time dateTime={revision.created_at}>{formatDate(revision.created_at)}</time>
            {revision.source_version !== null && ` from revision ${revision.source_version}`}
            {revision.published_at && <> · Last published <time dateTime={revision.published_at}>{formatDate(revision.published_at)}</time></>}
          </p>
        </div>
        {base.published_revision !== null && revision.status !== "published" && <StatusPill tone="success">In use: revision {base.published_revision}</StatusPill>}
      </div>
      {notice && <p role="status" className="rounded-md border border-success-border bg-success-soft p-3 text-sm font-medium text-success">{notice}</p>}
      {revision.change_note && <p className="text-sm break-words text-muted-foreground">Note: {revision.change_note}</p>}
      {stale.length > 0 && (
        <Notice tone="danger" title="Revoked content">
          <p>{stale.length} document version{stale.length === 1 ? " is" : "s are"} revoked. Revoked content is excluded from every answer immediately and this revision cannot be published or restored.</p>
        </Notice>
      )}
      <div className="flex flex-wrap gap-2">
        {canTest && revision.members.length > 0 && (
          <Button size="sm" asChild>
            <a href={`/admin/playground?knowledge=${encodeURIComponent(base.key)}&knowledgeRevision=${revision.version}`}>
              <FlaskConical aria-hidden="true" /> Test in Playground
            </a>
          </Button>
        )}
        {revision.status === "draft" && can("knowledge:write") && (
          <Button size="sm" variant="outline" disabled={!revision.members.length} onClick={() => setDialog("submit")}><Send aria-hidden="true" /> Submit for review</Button>
        )}
        {revision.status === "in_review" && can("knowledge:approve") && !contributor && (
          <>
            <Button size="sm" variant="outline" onClick={() => setDialog("approve")}><CheckCircle2 aria-hidden="true" /> Approve</Button>
            <Button size="sm" variant="outline" onClick={() => setDialog("reject")}><XCircle aria-hidden="true" /> Reject</Button>
          </>
        )}
        {revision.status === "approved" && can("knowledge:publish") && !contributor && (
          <Button size="sm" onClick={() => setDialog("publish")}><Send aria-hidden="true" /> Publish revision</Button>
        )}
        {revision.status === "superseded" && can("knowledge:publish") && stale.length === 0 && (
          <Button size="sm" variant="outline" onClick={() => setDialog("restore")}><RotateCcw aria-hidden="true" /> Restore</Button>
        )}
        {["draft", "in_review", "approved"].includes(revision.status) && can("knowledge:write") && (
          <Button size="sm" variant="ghost" onClick={() => setDialog("withdraw")}>Withdraw</Button>
        )}
      </div>
      {contributor && ["in_review", "approved"].includes(revision.status) && (can("knowledge:approve") || can("knowledge:publish")) && (
        <Notice tone="info" title="Needs an independent reviewer">
          <p>You contributed to this revision, so you can't approve or publish it. Ask another knowledge reviewer or an administrator.</p>
        </Notice>
      )}
      <Facts columns={3} items={[
        ["Documents", revision.members.length],
        ["Indexed", revision.embedding_complete ? "All sections" : "Indexing in progress"],
        ["Based on published", revision.base_published_version === null ? (revision.status === "draft" ? "Set on submission" : "None") : `Revision ${revision.base_published_version}`],
      ]} />
      <section>
        <h3 className="mb-2 text-sm font-semibold">Documents in this revision</h3>
        {revision.members.length ? (
          <div className="overflow-x-auto rounded-md border" tabIndex={0} role="region" aria-label="Documents in this revision">
            <table className="w-full min-w-[34rem] text-left text-sm">
              <thead className="bg-muted text-xs text-muted-foreground">
                <tr>{["Document", "Version", "Effective", "Sections", "Findings", ""].map((label, index) =>
                  <th key={index} scope="col" className="px-3 py-2 font-semibold">{label}</th>)}</tr>
              </thead>
              <tbody className="divide-y">
                {revision.members.map((member) => (
                  <tr key={member.document_id}>
                    <td className="px-3 py-2">
                      <a className="font-medium text-primary underline-offset-4 hover:underline"
                        href={`${basePath(base.key)}?view=documents&document=${encodeURIComponent(member.document_key)}&version=${member.document_version}`}>{member.title}</a>
                      <p className="text-xs text-muted-foreground">{member.document_key} · precedence {member.precedence}</p>
                    </td>
                    <td className="px-3 py-2">v{member.document_version}{member.revoked && <StatusPill tone="danger" className="ml-2">Revoked</StatusPill>}</td>
                    <td className="px-3 py-2 whitespace-nowrap">{member.effective_from}</td>
                    <td className="px-3 py-2">{member.chunk_count}</td>
                    <td className="px-3 py-2 text-xs">{Object.keys(member.findings).map((code) => findingLabel[code] ?? code).join(", ") || "—"}</td>
                    <td className="px-3 py-2 text-right">
                      {revision.status === "draft" && can("knowledge:write") && (
                        <Button size="sm" variant="ghost" onClick={() => { void adminApi.removeMember(base.key, revision.version, member.document_key).then(() => { retry(); reload(); }); }}>Remove</Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="text-sm text-muted-foreground">No documents yet.</p>}
      </section>
      {revision.status === "draft" && can("knowledge:write") && (
        <MemberEditor base={base} revision={revision} documents={documents} changed={() => { retry(); reload(); }} />
      )}
      <section className="grid gap-4 border-t pt-4 md:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-semibold">Contributors</h3>
          {revision.contributors.length ? (
            <ul className="space-y-1 text-sm">
              {revision.contributors.map((entry) => (
                <li key={entry.user_id}>{entry.username ?? entry.user_id}{entry.user_id === user.id && " (you)"} <span className="text-muted-foreground">· {reasonLabel[entry.reason] ?? entry.reason}</span></li>
              ))}
            </ul>
          ) : <p className="text-sm text-muted-foreground">None recorded.</p>}
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold">Review</h3>
          {revision.review ? (
            <div className="space-y-1 text-sm">
              <p><StatusPill tone={revision.review.decision === "approved" ? "success" : "danger"}>{revision.review.decision === "approved" ? "Approved" : "Rejected"}</StatusPill> by {revision.review.reviewer_username ?? revision.review.reviewer_id}</p>
              <p className="text-muted-foreground break-words">{revision.review.note}</p>
              {revision.review.evidence_trace_ids.map((traceId) => (
                <p key={traceId}><a className="text-xs text-primary underline underline-offset-4" href={tracePath(traceId)}>Test {traceId.slice(0, 8)}…</a></p>
              ))}
            </div>
          ) : <p className="text-sm text-muted-foreground">{revision.status === "in_review" ? "Waiting for an independent reviewer." : "Not reviewed."}</p>}
        </div>
      </section>
      {revision.manifest_sha256 && <p className="text-xs break-all text-muted-foreground">Content fingerprint <code>{revision.manifest_sha256}</code></p>}
      {dialog === "submit" && <SubmitDialog base={base} revision={revision} close={() => setDialog(null)} done={() => finished(`Revision ${revision.version} submitted for review.`)} />}
      {(dialog === "approve" || dialog === "reject") && (
        <ReviewDialog base={base} revision={revision} approve={dialog === "approve"} close={() => setDialog(null)}
          done={() => finished(`Revision ${revision.version} ${dialog === "approve" ? "approved" : "rejected"}.`)} />
      )}
      {dialog === "publish" && (
        <NoteDialog title={`Publish revision ${revision.version}`} confirm="Confirm publication" close={() => setDialog(null)}
          description={`Assistants that use this knowledge base will answer from revision ${revision.version} from the next question, with no restart.`}
          done={() => finished(`Revision ${revision.version} is now published.`)}
          run={(note) => adminApi.publishRevision(base.key, revision.version, base.published_revision_id, note)}>
          <Notice tone="warning" title="Not approved for unrestricted use"><p>Publishing makes this content live for the reference application. AI answers can still be wrong.</p></Notice>
        </NoteDialog>
      )}
      {dialog === "restore" && (
        <NoteDialog title={`Restore revision ${revision.version}`} confirm="Confirm restoration" close={() => setDialog(null)}
          description={`Revision ${revision.version} was independently approved when first published. Restoring makes it live again from the next question.`}
          done={() => finished(`Revision ${revision.version} has been restored.`)}
          run={(note) => adminApi.restoreRevision(base.key, revision.version, base.published_revision_id, note)}>
          <RestoreWarnings revision={revision} documents={documents} />
        </NoteDialog>
      )}
      {dialog === "withdraw" && (
        <NoteDialog title={`Withdraw revision ${revision.version}`} confirm="Withdraw revision" danger close={() => setDialog(null)}
          description="A withdrawn revision cannot be reviewed or published. Its history is kept."
          done={() => finished(`Revision ${revision.version} withdrawn.`)}
          run={(note) => adminApi.withdrawRevision(base.key, revision.version, note)} />
      )}
    </div>
  );
}

function RestoreWarnings({ revision, documents }: { revision: RevisionDetail; documents: KnowledgeDocument[] }) {
  const newer = revision.members.filter((member) => {
    const latest = documents.find((entry) => entry.document_key === member.document_key)?.latest.version ?? member.document_version;
    return latest > member.document_version;
  });
  if (!newer.length) return <Notice tone="info"><p>No newer versions of these documents exist.</p></Notice>;
  return (
    <Notice tone="warning" title="Newer document versions exist">
      <p>{newer.map((member) => member.title).join(", ")} {newer.length === 1 ? "has" : "have"} newer versions than the ones in this revision. Restoring brings back the older content.</p>
    </Notice>
  );
}

function DocumentPanel({ base, documentKey, initialVersion, user, reload }: {
  base: KnowledgeBaseSummary; documentKey: string; initialVersion: number | null; user: CurrentUser; reload: () => void;
}) {
  const loadVersions = useCallback(() => adminApi.documentVersions(base.key, documentKey), [base.key, documentKey]);
  const versions = useRemote(loadVersions);
  const [selected, setSelected] = useState<number | null>(initialVersion);
  const [tab, setTab] = useState<"sections" | "text">("sections");
  const [dialog, setDialog] = useState<"revoke" | "reprocess" | null>(null);
  const list = versions.remote.state === "ready" ? versions.remote.data : [];
  const version = list.find((entry) => entry.version === selected) ?? list[0];
  const number = version?.version ?? null;
  const loadDetail = useCallback(
    () => number === null ? Promise.resolve(null) : Promise.all([
      adminApi.documentVersion(base.key, documentKey, number), adminApi.documentChunks(base.key, documentKey, number),
    ]),
    [base.key, documentKey, number],
  );
  const detail = useRemote(loadDetail);
  const loaded = detail.remote.state === "ready" ? detail.remote.data : null;
  const content = loaded && loaded[0].version === number ? loaded : undefined;
  const processing = version?.state === "processing";
  const refreshVersions = versions.reload;
  const refreshDetail = detail.reload;
  useEffect(() => {
    if (!processing) return;
    const timer = window.setTimeout(() => { refreshVersions(); refreshDetail(); reload(); }, 2000);
    return () => window.clearTimeout(timer);
  }, [processing, refreshVersions, refreshDetail, reload, versions.remote]);

  if (versions.remote.state === "error") return <Problem error={versions.remote.error} retry={versions.retry} />;
  if (versions.remote.state === "loading") return <Loading label="Loading document…" />;
  if (!version) return <p className="text-sm text-muted-foreground">This document has no versions.</p>;

  function choose(next: number) {
    setSelected(next);
    writeQuery(base.key, { view: "documents", document: documentKey, version: next });
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">Selected document</p>
          <h2 className="mt-1 flex flex-wrap items-center gap-2 text-lg font-semibold">{version.title} <DocumentStatePill version={version} /></h2>
          <p className="mt-1 text-xs text-muted-foreground">{documentKey} · uploaded <time dateTime={version.created_at}>{formatDate(version.created_at)}</time>{version.created_by === user.id && " by you"}</p>
        </div>
        <div className="space-y-1">
          <Label htmlFor="document-version" className="text-xs">Version</Label>
          <select id="document-version" className={cn(selectClass, "w-48")} value={version.version} onChange={(event) => choose(Number(event.target.value))}>
            {list.map((entry) => <option key={entry.id} value={entry.version}>Version {entry.version} · {entry.revoked ? "revoked" : entry.state}</option>)}
          </select>
        </div>
      </div>
      {processing && <Notice tone="info" title="Indexing"><p>The sections are being embedded by the local model. This page refreshes automatically.</p></Notice>}
      {version.state === "failed" && (
        <Notice tone="danger" title="Processing failed">
          <p>Error code <code>{version.failure_code ?? "unknown"}</code>.{version.ingest_trace_id && user.permissions.includes("traces:read") && <> <a className="text-primary underline underline-offset-4" href={tracePath(version.ingest_trace_id)}>Open processing trace</a></>}</p>
        </Notice>
      )}
      {version.revoked && <Notice tone="danger" title="Revoked"><p>This version was revoked ({version.revocation_reason}). It is excluded from every answer and cannot be used in a revision.</p></Notice>}
      <div className="flex flex-wrap gap-2">
        {version.state === "failed" && user.permissions.includes("knowledge:write") && <Button size="sm" variant="outline" onClick={() => setDialog("reprocess")}>Retry processing</Button>}
        {!version.revoked && user.permissions.includes("knowledge:publish") && <Button size="sm" variant="outline" onClick={() => setDialog("revoke")}><ShieldX aria-hidden="true" /> Revoke version</Button>}
      </div>
      <Facts columns={3} items={[
        ["Effective from", version.effective_from],
        ["Review by", version.review_due ?? "Not set"],
        ["Precedence", version.precedence],
        ["Format", version.media_type.split("/").pop()?.replace("vnd.openxmlformats-officedocument.wordprocessingml.document", "docx") ?? version.media_type],
        ["Size", `${(version.source_bytes / 1024).toFixed(1)} KiB`],
        ["Sections", version.chunk_count],
      ]} />
      <section>
        <h3 className="mb-2 text-sm font-semibold">Reviewer findings</h3>
        <Findings findings={version.findings} />
      </section>
      <details className="text-xs text-muted-foreground">
        <summary className="w-fit cursor-pointer py-1 font-medium">Fingerprints</summary>
        <p className="mt-1 break-all">Original file SHA-256 <code>{version.original_sha256}</code></p>
        <p className="break-all">Extracted text SHA-256 <code>{version.normalized_sha256}</code></p>
      </details>
      <div role="tablist" aria-label="Document content" className="flex gap-1 border-b">
        {(["sections", "text"] as const).map((name) => (
          <button key={name} type="button" role="tab" aria-selected={tab === name} onClick={() => setTab(name)}
            className={cn("-mb-px border-b-2 px-3 py-1.5 text-sm font-medium transition-colors duration-150",
              tab === name ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {name === "sections" ? "Extracted sections" : "Extracted text"}
          </button>
        ))}
      </div>
      {content === undefined && detail.remote.state !== "error" && <Loading label="Loading content…" />}
      {detail.remote.state === "error" && <Problem error={detail.remote.error} retry={detail.retry} />}
      {content && (tab === "sections" ? (
        <ol className="space-y-2" aria-label="Extracted sections">
          {content[1].map((chunk) => (
            <li key={chunk.id} className="rounded-md border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium break-words">{chunk.section_path.split(" > ").slice(1).join(" › ") || chunk.section_path}</p>
                <span className="flex items-center gap-2 text-xs text-muted-foreground">
                  {chunk.section_ref && <code>{chunk.section_ref}</code>}
                  <span>{chunk.content.length} characters</span>
                  <StatusPill tone={chunk.embedded ? "success" : "info"}>{chunk.embedded ? "Indexed" : "Pending"}</StatusPill>
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 whitespace-pre-wrap break-words text-muted-foreground">{chunk.content}</p>
            </li>
          ))}
        </ol>
      ) : (
        <pre tabIndex={0} aria-label="Extracted document text" className="max-h-[36rem] overflow-auto rounded-md border bg-muted p-4 text-sm leading-6 whitespace-pre-wrap break-words">
          {content[0].text.split("\n").map((line, index) => (
            <span key={index} className="block"><span aria-hidden="true" className="mr-3 inline-block w-8 text-right text-xs text-muted-foreground select-none">{index + 1}</span>{line || " "}</span>
          ))}
        </pre>
      ))}
      {dialog === "reprocess" && (
        <NoteDialog title="Retry processing" confirm="Retry" close={() => setDialog(null)}
          description="The sections are embedded again by the local model. The content does not change."
          done={() => { setDialog(null); versions.retry(); reload(); }}
          run={(note) => adminApi.reprocessDocument(base.key, documentKey, version.version, note)} />
      )}
      {dialog === "revoke" && <RevokeDialog base={base} documentKey={documentKey} version={version} close={() => setDialog(null)}
        done={() => { setDialog(null); versions.retry(); reload(); }} />}
    </div>
  );
}

function RevokeDialog({ base, documentKey, version, close, done }: {
  base: KnowledgeBaseSummary; documentKey: string; version: DocumentVersion; close: () => void; done: () => void;
}) {
  const [reason, setReason] = useState("incorrect_content");
  return (
    <NoteDialog title={`Revoke version ${version.version}`} confirm="Revoke permanently" danger close={close} done={done}
      description="Revoked content is excluded from every answer immediately, including the published revision, and cannot be used again. This cannot be undone."
      run={(note) => adminApi.revokeDocument(base.key, documentKey, version.version, reason, note)}>
      <div className="space-y-2">
        <Label htmlFor="revoke-reason">Reason</Label>
        <select id="revoke-reason" className={selectClass} value={reason} onChange={(event) => setReason(event.target.value)}>
          <option value="incorrect_content">Incorrect content</option>
          <option value="superseded_content">Superseded content</option>
          <option value="data_handling">Data handling concern</option>
          <option value="other">Other</option>
        </select>
      </div>
    </NoteDialog>
  );
}

function BaseDetails({ base, user, reload }: { base: KnowledgeBaseSummary; user: CurrentUser; reload: () => void }) {
  const [initial] = useState(readQuery);
  const [view, setView] = useState(initial.view);
  const [revision, setRevision] = useState<number | null>(initial.revision);
  const [documentKey, setDocumentKey] = useState<string | null>(initial.document);
  const [uploading, setUploading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const loadAll = useCallback(() => Promise.all([adminApi.revisions(base.key), adminApi.knowledgeDocuments(base.key)]), [base.key]);
  const { remote, retry, reload: reloadAll } = useRemote(loadAll);
  const refresh = useCallback(() => { reloadAll(); reload(); }, [reloadAll, reload]);
  const canWrite = user.permissions.includes("knowledge:write");

  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  if (remote.state === "loading") return <Loading label="Loading knowledge base…" />;
  const [revisions, documents] = remote.data;
  const selectedRevision = revisions.find((entry) => entry.version === revision) ?? revisions.find((entry) => entry.status === "published") ?? revisions[0];
  const selectedDocument = documents.find((entry) => entry.document_key === documentKey) ?? documents[0];

  async function newRevision() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const created = await adminApi.createRevision(base.key, base.published_revision, "");
      setView("revisions");
      setRevision(created.version);
      writeQuery(base.key, { view: "revisions", revision: created.version });
      refresh();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
      setCreating(false);
    }
  }

  return (
    <>
      <Button variant="ghost" size="sm" className="-ml-2 w-fit" asChild><a href="/admin/knowledge"><ArrowLeft aria-hidden="true" /> All knowledge bases</a></Button>
      <PageHeader section="Knowledge Base" title={base.name} description={base.description || "Versioned business documents for grounded answers."}
        actions={canWrite && (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => setUploading(true)}><Upload aria-hidden="true" /> Upload document</Button>
            <Button onClick={() => setCreating(true)} disabled={busy}><Plus aria-hidden="true" /> New revision</Button>
          </div>
        )} />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <code className="rounded border bg-card px-2 py-1 break-all">{base.key}</code>
        {base.published_revision === null ? <span className="text-muted-foreground">No published revision</span>
          : <StatusPill tone="success">Published: revision {base.published_revision}</StatusPill>}
        {base.awaiting_review > 0 && <StatusPill tone="info">{base.awaiting_review} awaiting review or publication</StatusPill>}
      </div>
      {base.revoked_in_published > 0 && (
        <Notice tone="danger" title="The published revision contains revoked content">
          <p>Revoked sections are already excluded from answers. Publish a revision without them so reviewers can see the replacement.</p>
        </Notice>
      )}
      {error !== null && <Problem error={error} />}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Card className="gap-3">
          <CardContent>
            <div role="tablist" aria-label="Knowledge base views" className="mb-3 grid grid-cols-2 gap-1 rounded-md bg-muted p-1">
              {(["revisions", "documents"] as const).map((name) => (
                <button key={name} type="button" role="tab" aria-selected={view === name}
                  onClick={() => { setView(name); writeQuery(base.key, { view: name === "documents" ? "documents" : null }); }}
                  className={cn("rounded px-2 py-1 text-sm font-medium transition-colors duration-150", view === name ? "bg-card shadow-xs" : "text-muted-foreground hover:text-foreground")}>
                  {name === "revisions" ? <><History className="mr-1 inline size-3.5" aria-hidden="true" />Revisions</> : <><FileText className="mr-1 inline size-3.5" aria-hidden="true" />Documents</>}
                </button>
              ))}
            </div>
            {view === "revisions" ? (
              revisions.length ? (
                <ul className="space-y-1.5" aria-label="Revision history">
                  {revisions.map((entry) => (
                    <li key={entry.id}>
                      <button type="button" aria-pressed={entry.id === selectedRevision?.id}
                        onClick={() => { setRevision(entry.version); writeQuery(base.key, { revision: entry.version }); }}
                        className={cn("flex w-full flex-col gap-0.5 rounded-md border px-3 py-2 text-left transition-colors duration-150 hover:bg-muted",
                          entry.id === selectedRevision?.id ? "border-primary/40 bg-secondary" : "border-transparent")}>
                        <span className="flex items-center justify-between gap-2 text-sm font-medium">Revision {entry.version} <RevisionStatusPill status={entry.status} /></span>
                        <span className="line-clamp-2 text-xs text-muted-foreground">{entry.document_count} document{entry.document_count === 1 ? "" : "s"} · {formatDate(entry.created_at)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : <p className="text-sm text-muted-foreground">No revisions yet. Upload documents, then create a revision.</p>
            ) : documents.length ? (
              <ul className="space-y-1.5" aria-label="Documents">
                {documents.map((entry) => (
                  <li key={entry.id}>
                    <button type="button" aria-pressed={entry.id === selectedDocument?.id}
                      onClick={() => { setDocumentKey(entry.document_key); writeQuery(base.key, { view: "documents", document: entry.document_key }); }}
                      className={cn("flex w-full flex-col gap-0.5 rounded-md border px-3 py-2 text-left transition-colors duration-150 hover:bg-muted",
                        entry.id === selectedDocument?.id ? "border-primary/40 bg-secondary" : "border-transparent")}>
                      <span className="flex items-center justify-between gap-2 text-sm font-medium"><span className="truncate">{entry.latest.title}</span> <DocumentStatePill version={entry.latest} /></span>
                      <span className="text-xs text-muted-foreground">{entry.document_key} · {entry.versions} version{entry.versions === 1 ? "" : "s"}</span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-muted-foreground">No documents yet.</p>}
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            {view === "revisions" ? (selectedRevision
              ? <RevisionPanel key={selectedRevision.id} base={base} summary={selectedRevision} user={user} documents={documents} reload={refresh} />
              : <EmptyState icon={<BookOpenText className="size-5" aria-hidden="true" />} text="Revisions appear here. A revision is the set of document versions an assistant answers from." />)
              : (selectedDocument
                ? <DocumentPanel key={selectedDocument.id} base={base} documentKey={selectedDocument.document_key}
                  initialVersion={selectedDocument.document_key === initial.document ? initial.version : null} user={user} reload={refresh} />
                : <EmptyState icon={<FileText className="size-5" aria-hidden="true" />} text="Uploaded documents appear here with their extracted sections." />)}
          </CardContent>
        </Card>
      </div>
      {uploading && <UploadDialog base={base} documents={documents} close={() => setUploading(false)} uploaded={(version) => {
        setUploading(false);
        setView("documents");
        setDocumentKey(version.document_key);
        writeQuery(base.key, { view: "documents", document: version.document_key, version: version.version });
        refresh();
      }} />}
      {creating && (
        <Dialog open onOpenChange={(open) => { if (!open && !busy) setCreating(false); }} title="Create revision"
          description={base.published_revision === null ? "The new draft starts empty. Add documents, then submit it for independent review."
            : `The new draft starts with the documents of published revision ${base.published_revision}. Change them, then submit it for independent review.`}>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setCreating(false)} disabled={busy}>Cancel</Button>
            <Button onClick={() => { void newRevision(); }} disabled={busy}>{busy ? "Creating…" : "Create draft"} <ArrowRight aria-hidden="true" /></Button>
          </div>
        </Dialog>
      )}
    </>
  );
}

function EmptyState({ icon, text }: { icon: ReactNode; text: string }) {
  return <div className="space-y-2 text-muted-foreground">{icon}<p className="text-sm">{text}</p></div>;
}

export function KnowledgeBasePage({ baseKey, user }: { baseKey: string; user: CurrentUser }) {
  const load = useCallback(async () => (await adminApi.knowledgeBases()).find(({ key }) => key === baseKey) ?? null, [baseKey]);
  const { remote, retry, reload } = useRemote(load);
  if (remote.state === "error") return <Problem error={remote.error} retry={retry} />;
  if (remote.state === "loading") return <Loading label="Loading knowledge base…" />;
  if (remote.data === null) return <PageHeader section="Knowledge Base" title="Knowledge base not found" description="This knowledge base does not exist."
    actions={<Button asChild variant="outline"><a href="/admin/knowledge">Open Knowledge Base <ArrowRight aria-hidden="true" /></a></Button>} />;
  return <BaseDetails base={remote.data} user={user} reload={reload} />;
}
