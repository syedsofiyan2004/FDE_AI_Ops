import { ClipboardList, RefreshCw, Search } from "lucide-react";
import { Fragment, useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { adminApi, type AuditEvent, type CurrentUser } from "@/features/admin/api";
import { formatMoment, normalizeReferenceId, tracePath } from "@/features/admin/trace-format";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";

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
};
const targets: Record<string, string> = {
  prompt: "Prompt", prompt_version: "Prompt version", runtime_config_version: "Runtime configuration",
  user: "User account", session: "Session",
};
const labels: Record<string, string> = {
  version: "Version", active_version: "Active version", status: "Status",
  source_version: "Copied from version", restored_from_version: "Restored from version", bundles: "Role bundles",
  model: "Model", temperature: "Temperature", max_output_tokens: "Maximum output tokens",
  timeout_seconds: "Request timeout (s)", keep_alive: "Keep-alive",
};
const empty = { actor: "", from: "", through: "", action: "", target: "" };
const linkStyle = "text-primary underline underline-offset-4 focus-visible:outline-2";
const label = (values: Record<string, string>, key: string) => Object.hasOwn(values, key) ? values[key] ?? key : key;

function day(value: string, offset: number): string {
  const date = new Date(`${value}T00:00:00`);
  if (offset) date.setDate(date.getDate() + offset);
  return date.toISOString();
}

function queryFor(filters: typeof empty): URLSearchParams {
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
  return "—";
}

function targetName(event: AuditEvent): string {
  if (event.prompt) return event.prompt.key + (event.prompt.version === null ? "" : ` · v${event.prompt.version}`);
  const name = label(targets, event.target_type);
  const version = event.after?.version;
  return event.target_type === "runtime_config_version" && typeof version === "number" ? `${name} · v${version}` : name;
}

function EventDetails({ event, user }: { event: AuditEvent; user: CurrentUser }) {
  const before = fields(event.before);
  const after = fields(event.after);
  const keys = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  const version = event.after?.version;
  const reference = event.trace_id ? normalizeReferenceId(event.trace_id) : null;
  const prompt = event.prompt;
  return (
    <section id={`event-${event.id}`} aria-label="Event details" className="space-y-4 rounded-lg border bg-background p-4">
      <h3 className="font-semibold">{label(actions, event.action)} details</h3>
      <dl className="grid gap-3 text-xs sm:grid-cols-2">
        <div><dt className="text-muted-foreground">Event ID</dt><dd className="font-mono break-all">{event.id}</dd></div>
        <div><dt className="text-muted-foreground">Target ID</dt><dd className="font-mono break-all">{event.target_id ?? "Not recorded"}</dd></div>
        {event.actor_id && <div><dt className="text-muted-foreground">Actor ID</dt><dd className="font-mono break-all">{event.actor_id}</dd></div>}
        {reference && <div><dt className="text-muted-foreground">Request reference ID</dt><dd className="font-mono break-all">{reference}</dd></div>}
      </dl>
      {event.change_note && <div className="space-y-1">
        <h4 className="text-xs font-semibold">Change note</h4>
        <p className="text-sm break-words whitespace-pre-wrap">{event.change_note}</p>
      </div>}
      {keys.length ? (
        <table className="w-full table-fixed text-left text-sm">
          <caption className="sr-only">Recorded before and after values</caption>
          <thead className="bg-muted text-xs"><tr>
            <th scope="col" className="p-2">Field</th><th scope="col" className="p-2">Before</th><th scope="col" className="p-2">After</th>
          </tr></thead>
          <tbody className="divide-y">
            {keys.map((key) => <tr key={key}>
              <th scope="row" className="p-2 font-medium break-words">{label(labels, key)}</th>
              <td className="p-2 break-words text-muted-foreground">{valueText(before[key])}</td>
              <td className="p-2 break-words">{valueText(after[key])}</td>
            </tr>)}
          </tbody>
        </table>
      ) : <p className="text-sm text-muted-foreground">No before or after values were recorded for this event.</p>}
      <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
        {prompt && user.permissions.includes("prompts:read") &&
          <a className={linkStyle} href={`/admin/prompts/${encodeURIComponent(prompt.key)}${prompt.version === null ? "" : `?version=${prompt.version}`}`}>Open prompt history</a>}
        {event.target_type === "runtime_config_version" && typeof version === "number" && user.permissions.includes("config:read") &&
          <a className={linkStyle} href={`/admin/configuration?version=${version}`}>Open configuration history</a>}
        {reference && user.permissions.includes("traces:read") &&
          <a className={linkStyle} href={tracePath(reference)}>Open request trace</a>}
      </div>
      {reference && user.permissions.includes("traces:read") &&
        <p className="text-xs text-muted-foreground">The trace shows the administrative request, not the employee execution. Traces can expire before audit history.</p>}
    </section>
  );
}

export function AuditPage({ user }: { user: CurrentUser }) {
  const [filters, setFilters] = useState(empty);
  const [query, setQuery] = useState(() => queryFor(empty));
  const [cursor, setCursor] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [validation, setValidation] = useState("");
  const load = useCallback(() => {
    const params = new URLSearchParams(query);
    if (cursor) params.set("before_id", cursor);
    return adminApi.auditEvents(params);
  }, [query, cursor]);
  const { remote, retry, setRemote } = useRemote(load);

  function apply(next: typeof empty) {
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

  const rows = remote.state === "ready" ? remote.data.slice(0, pageSize) : [];
  const last = rows.at(-1);
  return (
    <>
      <PageHeader section="Governance" title="Audit history"
        description="Review administrative changes and account activity. Audit history is read-only."
        actions={<Button variant="outline" onClick={retry}><RefreshCw aria-hidden="true" /> Refresh</Button>} />
      <Card><CardContent>
        <h2 className="mb-4 font-semibold">Filter activity</h2>
        <form className="space-y-4" onSubmit={submit}>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <div className="space-y-2"><Label htmlFor="audit-actor">Actor username</Label>
              <Input id="audit-actor" placeholder="Exact username" value={filters.actor} maxLength={64}
                pattern="[A-Za-z0-9][A-Za-z0-9._\\-]{2,63}" onChange={(e) => setFilters({ ...filters, actor: e.target.value })} /></div>
            <div className="space-y-2"><Label htmlFor="audit-from">From date</Label>
              <Input id="audit-from" type="date" max="9999-12-30" value={filters.from}
                onChange={(e) => setFilters({ ...filters, from: e.target.value })} /></div>
            <div className="space-y-2"><Label htmlFor="audit-through">Through date</Label>
              <Input id="audit-through" type="date" max="9999-12-30" value={filters.through}
                onChange={(e) => setFilters({ ...filters, through: e.target.value })} /></div>
            <div className="space-y-2"><Label htmlFor="audit-action">Action</Label>
              <select id="audit-action" className={selectClass} value={filters.action} onChange={(e) => setFilters({ ...filters, action: e.target.value })}>
                <option value="">All actions</option>{Object.entries(actions).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select></div>
            <div className="space-y-2"><Label htmlFor="audit-target">Target type</Label>
              <select id="audit-target" className={selectClass} value={filters.target} onChange={(e) => setFilters({ ...filters, target: e.target.value })}>
                <option value="">All targets</option>{Object.entries(targets).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select></div>
          </div>
          <p className="text-xs text-muted-foreground">Dates include the whole day in your browser’s local time zone.</p>
          {validation && <p role="alert" className="text-sm text-destructive">{validation}</p>}
          <div className="flex flex-wrap gap-2">
            <Button type="submit"><Search aria-hidden="true" /> Apply filters</Button>
            <Button type="button" variant="outline" onClick={() => { setFilters(empty); apply(empty); }}>Reset filters</Button>
          </div>
        </form>
      </CardContent></Card>
      <h2 className="font-semibold">Activity</h2>
      {remote.state === "loading" && <Loading label="Loading audit history…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (rows.length === 0 ?
        <Card><CardContent className="flex items-center gap-3 text-sm text-muted-foreground">
          <ClipboardList aria-hidden="true" /> No events match these filters.
        </CardContent></Card> :
        <Card className="overflow-hidden py-0"><div className="overflow-x-auto">
          <table className="w-full min-w-[35rem] text-left text-sm">
            <caption className="sr-only">Audit activity, newest first</caption>
            <thead className="bg-muted text-xs"><tr>
              {["Time", "Actor", "Action", "Target", "Details"].map((item) => <th key={item} className="px-3 py-3" scope="col">{item}</th>)}
            </tr></thead>
            <tbody className="divide-y">{rows.map((event) => (
              <Fragment key={event.id}>
                <tr className="align-middle">
                  <td className="px-3 py-3"><time dateTime={event.occurred_at}>{formatMoment(event.occurred_at)}</time></td>
                  <td className="px-3 py-3 break-words">{event.actor_username ?? (event.actor_id ? "Unknown account" : "Unattributed")}</td>
                  <td className="px-3 py-3 font-medium">{label(actions, event.action)}</td>
                  <td className="px-3 py-3 break-words">{targetName(event)}</td>
                  <td className="px-3 py-3">
                    <Button size="sm" variant="outline" aria-expanded={selected === event.id}
                      aria-controls={selected === event.id ? `event-${event.id}` : undefined}
                      onClick={() => setSelected(selected === event.id ? null : event.id)}>
                      {selected === event.id ? "Hide details" : "View details"}
                    </Button>
                  </td>
                </tr>
                {selected === event.id && <tr><td className="bg-muted/40 p-3" colSpan={5}><EventDetails event={event} user={user} /></td></tr>}
              </Fragment>
            ))}</tbody>
          </table>
        </div></Card>)}
      {(cursor || (remote.state === "ready" && remote.data.length > pageSize)) &&
        <div className="flex flex-wrap gap-2">
          {cursor && <Button variant="outline" onClick={() => page(null)}>Newest events</Button>}
          {remote.state === "ready" && remote.data.length > pageSize && last &&
            <Button variant="outline" onClick={() => page(last.id)}>Older events</Button>}
        </div>}
    </>
  );
}
