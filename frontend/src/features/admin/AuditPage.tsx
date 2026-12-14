import { ClipboardList, RefreshCw, Search } from "lucide-react";
import { useCallback, useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusPill } from "@/components/ui/status-pill";
import { adminApi, type AuditEvent, type CurrentUser } from "@/features/admin/api";
import { revisionQuery } from "@/features/admin/revision-selection";
import { formatMoment, normalizeReferenceId, tracePath } from "@/features/admin/trace-format";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const pageSize = 25;
const actions: Record<string, string> = {
  "account.created": "Account created",
  "account.bundles_changed": "Access changed",
  "auth.sign_in": "Signed in",
  "auth.sign_out": "Signed out",
  "auth.sign_in_failed": "Sign-in failed",
  "auth.throttled": "Sign-in rate limited",
  "config.updated": "Configuration saved",
  "config.restored": "Configuration restored",
  "prompt.created": "Prompt created",
  "prompt.version_created": "Prompt draft saved",
  "prompt.published": "Prompt published",
  "prompt.rolled_back": "Prompt rolled back",
  "knowledge.base_created": "Knowledge base created",
  "knowledge.document_uploaded": "Document uploaded",
  "knowledge.document_reprocessed": "Document reprocessed",
  "knowledge.document_revoked": "Document revoked",
  "knowledge.revision_created": "Knowledge revision created",
  "knowledge.member_set": "Revision document set",
  "knowledge.member_removed": "Revision document removed",
  "knowledge.revision_submitted": "Knowledge submitted for review",
  "knowledge.revision_approved": "Knowledge approved",
  "knowledge.revision_rejected": "Knowledge rejected",
  "knowledge.revision_withdrawn": "Knowledge revision withdrawn",
  "knowledge.published": "Knowledge published",
  "knowledge.restored": "Knowledge restored",
};
const targets: Record<string, string> = {
  prompt: "Prompt", prompt_version: "Prompt version", runtime_config_version: "Runtime configuration",
  user: "User account", session: "Session", knowledge_base: "Knowledge base",
  knowledge_document_version: "Document version", knowledge_revision: "Knowledge revision",
};
const labels: Record<string, string> = {
  version: "Version", active_version: "Active version", status: "Status",
  source_version: "Copied from version", restored_from_version: "Restored from version", bundles: "Role bundles",
  provider: "Provider", model: "Model", temperature: "Temperature", max_output_tokens: "Maximum output tokens",
  timeout_seconds: "Request timeout (s)", keep_alive: "Keep-alive", context_window: "Context window", seed: "Seed",
  retrieval: "Grounded answers", published_version: "Published revision", document_version: "Document version",
  document_count: "Documents", chunk_count: "Sections", state: "State", manifest_sha256: "Content fingerprint",
  normalized_sha256: "Text fingerprint", revoked: "Revoked", replaced: "Replaced a version", evidence_count: "Test references",
  knowledge_strategy: "Knowledge use",
};
type Filters = { actor: string; from: string; through: string; action: string; target: string };
const empty: Filters = { actor: "", from: "", through: "", action: "", target: "" };
const linkStyle = "text-primary underline underline-offset-4";
const label = (values: Record<string, string>, key: string) => Object.hasOwn(values, key) ? values[key] ?? key : key;

/** Initial filters may come from a link (for example from the configuration history). Unknown values are ignored. */
function filtersFromUrl(search: string): Filters {
  const params = new URLSearchParams(search);
  const date = (name: string) => /^\d{4}-\d{2}-\d{2}$/.test(params.get(name) ?? "") ? params.get(name) ?? "" : "";
  const actor = params.get("actor") ?? "";
  return {
    actor: /^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$/.test(actor) ? actor : "",
    from: date("from"), through: date("through"),
    action: Object.hasOwn(actions, params.get("action") ?? "") ? params.get("action") ?? "" : "",
    target: Object.hasOwn(targets, params.get("target") ?? "") ? params.get("target") ?? "" : "",
  };
}

function filtersToUrl(filters: Filters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
  const query = params.toString();
  return query ? `?${query}` : "";
}

function day(value: string, offset: number): string {
  const date = new Date(`${value}T00:00:00`);
  if (offset) date.setDate(date.getDate() + offset);
  return date.toISOString();
}

function queryFor(filters: Filters): URLSearchParams {
  const query = new URLSearchParams({ limit: String(pageSize + 1) });
  if (filters.actor.trim()) query.set("actor", filters.actor.trim());
  if (filters.from) query.set("start", day(filters.from, 0));
  if (filters.through) query.set("end", day(filters.through, 1));
  if (filters.action) query.set("action", filters.action);
  if (filters.target) query.set("target_type", filters.target);
  return query;
}

function fields(snapshot: AuditEvent["before"]): Record<string, unknown> {
  if (!snapshot) return {};
  const { settings, ...summary } = snapshot;
  return typeof settings === "object" && settings !== null && !Array.isArray(settings)
    ? { ...summary, ...settings } : summary;
}

function valueText(value: unknown): string {
  if (value === undefined) return "—";
  if (value === null) return "None";
  if (Array.isArray(value)) return value.length ? value.map(valueText).join(", ") : "None";
  if (typeof value === "number" || typeof value === "string" || typeof value === "boolean") return String(value);
  if (typeof value === "object") {
    return Object.entries(value).map(([key, item]) => `${key.replaceAll("_", " ")} ${valueText(item)}`).join(" · ") || "—";
  }
  return "—";
}

function targetName(event: AuditEvent): string {
  if (event.prompt) return event.prompt.key + (event.prompt.version === null ? "" : ` · v${event.prompt.version}`);
  const name = label(targets, event.target_type);
  const version = event.after?.version;
  return event.target_type === "runtime_config_version" && typeof version === "number" ? `${name} · v${version}` : name;
}

function actionTone(action: string) {
  if (action === "auth.sign_in_failed" || action === "auth.throttled") return "danger" as const;
  if (action.endsWith("restored") || action.endsWith("rolled_back")) return "warning" as const;
  if (action.startsWith("config") || action.startsWith("prompt") || action.startsWith("account")) return "info" as const;
  return "neutral" as const;
}

function EventDetails({ event, user }: { event: AuditEvent; user: CurrentUser }) {
  const before = fields(event.before);
  const after = fields(event.after);
  const keys = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  const changed = keys.filter((key) => valueText(before[key]) !== valueText(after[key]));
  const version = event.after?.version;
  const reference = event.trace_id ? normalizeReferenceId(event.trace_id) : null;
  const prompt = event.prompt;
  return (
    <section id={`event-${event.id}`} aria-label="Event details" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold">{label(actions, event.action)} details</h3>
        <StatusPill>Read-only</StatusPill>
      </div>
      <p className="text-sm text-muted-foreground">
        <time dateTime={event.occurred_at}>{formatMoment(event.occurred_at)}</time> · {event.actor_username ?? (event.actor_id ? "Unknown account" : "Unattributed")} · {targetName(event)}
      </p>
      {event.change_note && <div className="space-y-1">
        <h4 className="text-xs font-semibold">Change note</h4>
        <p className="text-sm break-words whitespace-pre-wrap">{event.change_note}</p>
      </div>}
      {keys.length ? (
        <div className="space-y-2">
          <p className="text-sm font-medium">
            {changed.length === 0 ? "No recorded value changed." : `${changed.length} recorded ${changed.length === 1 ? "value" : "values"} changed:`}
          </p>
          {changed.length > 0 && (
            <ul className="space-y-0.5 text-sm text-muted-foreground">
              {changed.map((key) => <li key={key}>{label(labels, key)}: {valueText(before[key])} → {valueText(after[key])}</li>)}
            </ul>
          )}
          <div className="overflow-x-auto rounded-md border">
            <table className="w-full table-fixed text-left text-sm">
              <caption className="sr-only">Recorded before and after values</caption>
              <thead className="bg-muted text-xs"><tr>
                <th scope="col" className="w-[40%] p-2">Field</th><th scope="col" className="p-2">Before</th><th scope="col" className="p-2">After</th>
              </tr></thead>
              <tbody className="divide-y">
                {keys.map((key) => {
                  const differs = valueText(before[key]) !== valueText(after[key]);
                  return (
                    <tr key={key} className={cn(differs && "bg-warning-soft/60")}>
                      <th scope="row" className="p-2 font-medium break-words">{label(labels, key)}</th>
                      <td className="p-2 break-words text-muted-foreground">{valueText(before[key])}</td>
                      <td className={cn("p-2 break-words", differs && "font-semibold")}>{valueText(after[key])}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : <p className="text-sm text-muted-foreground">No before or after values were recorded for this event.</p>}
      <dl className="grid gap-3 text-xs sm:grid-cols-2">
        <div><dt className="text-muted-foreground">Event ID</dt><dd className="font-mono break-all">{event.id}</dd></div>
        <div><dt className="text-muted-foreground">Target ID</dt><dd className="font-mono break-all">{event.target_id ?? "Not recorded"}</dd></div>
        {event.actor_id && <div><dt className="text-muted-foreground">Actor ID</dt><dd className="font-mono break-all">{event.actor_id}</dd></div>}
        {reference && <div><dt className="text-muted-foreground">Request reference ID</dt><dd className="font-mono break-all">{reference}</dd></div>}
      </dl>
      <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
        {prompt && (prompt.version === null || event.target_id) && user.permissions.includes("prompts:read") &&
          <a className={linkStyle} href={`/admin/prompts/${encodeURIComponent(prompt.key)}${prompt.version !== null && event.target_id ? revisionQuery(prompt.version, event.target_id) : ""}`}>Open prompt history</a>}
        {event.target_type === "runtime_config_version" && typeof version === "number" && event.target_id && user.permissions.includes("config:read") &&
          <a className={linkStyle} href={`/admin/configuration${revisionQuery(version, event.target_id)}`}>Open configuration history</a>}
        {reference && user.permissions.includes("traces:read") &&
          <a className={linkStyle} href={tracePath(reference)}>Open request trace</a>}
      </div>
      {reference && user.permissions.includes("traces:read") &&
        <p className="text-xs text-muted-foreground">The trace shows the administrative request, not an AI execution. Traces can expire before audit history.</p>}
    </section>
  );
}

export function AuditPage({ user }: { user: CurrentUser }) {
  const [filters, setFilters] = useState<Filters>(() => filtersFromUrl(window.location.search));
  const [query, setQuery] = useState(() => queryFor(filtersFromUrl(window.location.search)));
  const [cursor, setCursor] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [validation, setValidation] = useState("");
  const panel = useRef<HTMLDivElement>(null);
  const load = useCallback(() => {
    const params = new URLSearchParams(query);
    if (cursor) params.set("before_id", cursor);
    return adminApi.auditEvents(params);
  }, [query, cursor]);
  const { remote, retry, setRemote } = useRemote(load);

  function apply(next: Filters) {
    setValidation("");
    if (next.from && next.through && next.from > next.through) {
      setValidation("The start date must be on or before the end date.");
      return;
    }
    try {
      setQuery(queryFor(next));
    } catch {
      setValidation("Enter valid dates.");
      return;
    }
    window.history.replaceState(null, "", `/admin/audit${filtersToUrl(next)}`);
    setCursor(null);
    setSelected(null);
    setRemote({ state: "loading" });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    apply(filters);
  }

  function page(cursorId: string | null) {
    setCursor(cursorId);
    setSelected(null);
    setRemote({ state: "loading" });
  }

  function toggle(id: string) {
    const opening = selected !== id;
    setSelected(opening ? id : null);
    // Below the side-by-side breakpoint the details sit under the table, so bring them into view.
    if (opening && typeof window.matchMedia === "function" && !window.matchMedia("(min-width: 1280px)").matches) {
      window.setTimeout(() => panel.current?.focus(), 0);
    }
  }

  const rows = remote.state === "ready" ? remote.data.slice(0, pageSize) : [];
  const last = rows.at(-1);
  const current = rows.find((event) => event.id === selected);
  return (
    <>
      <PageHeader section="Govern" title="Change History"
        description="Review who changed prompts, runtime settings and access, when, and why. The audit history is read-only: it cannot be edited, deleted or exported here."
        actions={<Button variant="outline" onClick={retry}><RefreshCw aria-hidden="true" /> Refresh</Button>} />
      <Card className="py-4"><CardContent>
        <form className="space-y-3" onSubmit={submit}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-[repeat(5,minmax(0,1fr))_auto] xl:items-end">
            <div className="space-y-1.5"><Label htmlFor="audit-actor">Actor username</Label>
              <Input id="audit-actor" placeholder="Exact username" value={filters.actor} maxLength={64}
                pattern="[A-Za-z0-9][A-Za-z0-9._\\-]{2,63}" onChange={(e) => setFilters({ ...filters, actor: e.target.value })} /></div>
            <div className="space-y-1.5"><Label htmlFor="audit-from">From date</Label>
              <Input id="audit-from" type="date" max="9999-12-30" value={filters.from}
                onChange={(e) => setFilters({ ...filters, from: e.target.value })} /></div>
            <div className="space-y-1.5"><Label htmlFor="audit-through">Through date</Label>
              <Input id="audit-through" type="date" max="9999-12-30" value={filters.through}
                onChange={(e) => setFilters({ ...filters, through: e.target.value })} /></div>
            <div className="space-y-1.5"><Label htmlFor="audit-action">Action</Label>
              <select id="audit-action" className={selectClass} value={filters.action} onChange={(e) => setFilters({ ...filters, action: e.target.value })}>
                <option value="">All actions</option>{Object.entries(actions).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select></div>
            <div className="space-y-1.5"><Label htmlFor="audit-target">Target type</Label>
              <select id="audit-target" className={selectClass} value={filters.target} onChange={(e) => setFilters({ ...filters, target: e.target.value })}>
                <option value="">All targets</option>{Object.entries(targets).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select></div>
            <div className="flex flex-wrap gap-2 sm:col-span-2 lg:col-span-3 xl:col-span-1">
              <Button type="submit"><Search aria-hidden="true" /> Apply filters</Button>
              <Button type="button" variant="outline" onClick={() => { setFilters(empty); apply(empty); }}>Reset filters</Button>
            </div>
          </div>
          <p className="text-xs text-muted-foreground">Dates include the whole day in your browser’s local time zone. Newest events first.</p>
          {validation && <p role="alert" className="text-sm text-destructive">{validation}</p>}
        </form>
      </CardContent></Card>
      <h2 className="text-lg font-semibold">Activity</h2>
      {remote.state === "loading" && <Loading label="Loading audit history…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (rows.length === 0 ?
        <Card><CardContent className="flex items-center gap-3 text-sm text-muted-foreground">
          <ClipboardList aria-hidden="true" /> No events match these filters.
        </CardContent></Card> :
        <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_26rem]">
          <Card className="min-w-0 overflow-hidden py-0"><div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Audit activity">
            <table className="w-full min-w-[32rem] text-left text-sm">
              <caption className="sr-only">Audit activity, newest first</caption>
              <thead className="bg-muted text-xs"><tr>
                {["Time", "Actor", "Action", "Target", "Details"].map((item) => <th key={item} className="px-3 py-2.5" scope="col">{item}</th>)}
              </tr></thead>
              <tbody className="divide-y">{rows.map((event) => (
                <tr key={event.id} className={cn("align-middle transition-colors duration-150", selected === event.id ? "bg-secondary" : "hover:bg-muted/50")}>
                  <td className="px-3 py-2.5 whitespace-nowrap"><time dateTime={event.occurred_at}>{formatMoment(event.occurred_at)}</time></td>
                  <td className="px-3 py-2.5 whitespace-nowrap">{event.actor_username ?? (event.actor_id ? "Unknown account" : "Unattributed")}</td>
                  <td className="px-3 py-2.5 font-medium"><StatusPill tone={actionTone(event.action)}>{label(actions, event.action)}</StatusPill></td>
                  <td className="px-3 py-2.5 break-words">{targetName(event)}</td>
                  <td className="px-3 py-2.5">
                    <Button size="sm" variant="outline" aria-expanded={selected === event.id}
                      aria-controls={selected === event.id ? `event-${event.id}` : undefined}
                      onClick={() => toggle(event.id)}>
                      {selected === event.id ? "Hide details" : "View details"}
                    </Button>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div></Card>
          <div ref={panel} tabIndex={-1} className="min-w-0 outline-none xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:overflow-y-auto">
            {current ? (
              <Card className="py-5"><CardContent><EventDetails event={current} user={user} /></CardContent></Card>
            ) : (
              <p className="rounded-lg border border-dashed bg-card/60 p-4 text-sm text-muted-foreground">
                Select <strong className="font-medium">View details</strong> on an event to compare its recorded before and after values.
              </p>
            )}
          </div>
        </div>)}
      {(cursor || (remote.state === "ready" && remote.data.length > pageSize)) &&
        <div className="flex flex-wrap gap-2">
          {cursor && <Button variant="outline" onClick={() => page(null)}>Newest events</Button>}
          {remote.state === "ready" && remote.data.length > pageSize && last &&
            <Button variant="outline" onClick={() => page(last.id)}>Older events</Button>}
        </div>}
    </>
  );
}
