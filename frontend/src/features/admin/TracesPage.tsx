import { RefreshCw, RotateCcw, Search, SearchCode } from "lucide-react";
import { Fragment, useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AdminApiError, adminApi, type CurrentUser, type TraceSearchResult } from "@/features/admin/api";
import type { TraceOutcome, TraceSource } from "@/features/admin/contracts";
import {
  buildQuery, defaultFilters, filtersFromUrl, filtersToUrl, formatDuration, formatMoment,
  normalizeReferenceId, sourceLabels, timeRanges, tracePath, type TraceFilters,
} from "@/features/admin/trace-format";
import { Loading, PageHeader, Problem, selectClass } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const badge = "inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium whitespace-nowrap";

export function SourceBadge({ source }: { source: TraceSource | null }) {
  if (source === null) return <span className={cn(badge, "bg-slate-100 text-slate-700")}>Unknown source</span>;
  return (
    <span className={cn(badge, source === "employee_assistant"
      ? "bg-sky-100 text-sky-900" : "bg-violet-100 text-violet-900")}>
      {sourceLabels[source]}
    </span>
  );
}

/** Lets snake_case codes wrap after an underscore instead of mid-word. */
export function Breakable({ text }: { text: string }) {
  return <>{text.split("_").map((part, index) => <Fragment key={index}>{index > 0 && <>_<wbr /></>}{part}</Fragment>)}</>;
}

export function OutcomeBadge({ outcome }: { outcome: TraceOutcome }) {
  return (
    <span className={cn(badge, outcome === "failed" ? "bg-red-100 text-red-900"
      : outcome === "unknown" ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900")}>
      {outcome === "failed" ? "Failed" : outcome === "unknown" ? "Unknown" : "Succeeded"}
    </span>
  );
}

function ReferenceLookup() {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const traceId = normalizeReferenceId(value);
    if (traceId === null) {
      setError("Enter the 32-character reference ID shown with an assistant reply, a playground result or an error.");
      return;
    }
    window.location.assign(tracePath(traceId));
  }

  return (
    <Card>
      <CardContent>
        <form className="flex flex-wrap items-end gap-3" onSubmit={submit} noValidate>
          <div className="min-w-64 flex-1 space-y-1.5">
            <Label htmlFor="trace-reference">Reference ID</Label>
            <Input id="trace-reference" className="font-mono" maxLength={64} autoComplete="off" spellCheck={false}
              placeholder="32-character reference ID" aria-invalid={error !== ""} aria-describedby="trace-reference-help"
              value={value} onChange={(event) => { setValue(event.target.value); setError(""); }} />
          </div>
          <Button disabled={!value.trim()}><SearchCode aria-hidden="true" /> Open trace</Button>
          <p id="trace-reference-help" className={cn("basis-full text-xs", error ? "text-destructive" : "text-muted-foreground")}>
            {error || "Employees see this ID when something goes wrong. Paste it to see exactly what happened."}
          </p>
        </form>
      </CardContent>
    </Card>
  );
}

function PromptKeyOptions() {
  const { remote } = useRemote(adminApi.prompts);
  return (
    <datalist id="trace-prompt-keys">
      {remote.state === "ready" && remote.data.map((prompt) => <option key={prompt.id} value={prompt.key}>{prompt.name}</option>)}
    </datalist>
  );
}

function Results({ result }: { result: TraceSearchResult }) {
  if (!result.items.length) {
    return (
      <Card>
        <CardContent className="space-y-1 py-2 text-sm">
          <p className="font-medium">No executions match these filters.</p>
          <p className="text-muted-foreground">
            Try a wider time range or fewer filters. Traces are kept for 7 days, and a new execution can take a few
            seconds to appear.
          </p>
        </CardContent>
      </Card>
    );
  }
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[56rem] text-left text-sm">
          <caption className="sr-only">Matching executions, newest first</caption>
          <thead className="bg-muted text-xs text-muted-foreground">
            <tr>{["Started", "Source", "Outcome", "Duration", "Prompt", "Configuration", "Reference ID"].map((label) =>
              <th key={label} scope="col" className="px-3 py-3 font-semibold">{label}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {result.items.map((item) => (
              <tr key={item.trace_id} className="align-top hover:bg-muted/50">
                <td className="px-3 py-3 whitespace-nowrap"><time dateTime={item.started_at}>{formatMoment(item.started_at)}</time></td>
                <td className="px-3 py-3 whitespace-nowrap"><SourceBadge source={item.source} /></td>
                <td className="px-3 py-3">
                  <OutcomeBadge outcome={item.outcome} />
                  {item.error_code && <p className="mt-1 font-mono text-xs text-muted-foreground"><Breakable text={item.error_code} /></p>}
                </td>
                <td className="px-3 py-3 whitespace-nowrap tabular-nums">{formatDuration(item.duration_ms)}</td>
                <td className="px-3 py-3">
                  {item.prompt ? <>{item.prompt.key}
                    {item.prompt.version !== null && <span className="whitespace-nowrap text-muted-foreground"> · v{item.prompt.version}</span>}</> : "—"}
                </td>
                <td className="px-3 py-3">
                  {item.configuration_version === null ? "—" : `v${item.configuration_version}`}
                  {item.model && <p className="mt-1 text-xs whitespace-nowrap text-muted-foreground">{item.model}</p>}
                </td>
                <td className="px-3 py-3">
                  <a className="font-mono text-xs text-primary underline-offset-4 hover:underline focus-visible:outline-2"
                    href={tracePath(item.trace_id)}>{item.trace_id.slice(0, 16)}<wbr />{item.trace_id.slice(16)}</a>
                  {!item.complete && <p className="mt-1 text-xs text-amber-800">Partial trace</p>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function TracesPage({ user }: { user: CurrentUser }) {
  const [filters, setFilters] = useState(() => filtersFromUrl(window.location.search));
  const [applied, setApplied] = useState(filters);
  const [formError, setFormError] = useState("");
  const load = useCallback(async () => {
    const built = buildQuery(applied, new Date());
    if ("error" in built) throw new AdminApiError(built.error, 422, null);
    return adminApi.searchTraces(built.query);
  }, [applied]);
  const { remote, retry, setRemote } = useRemote(load);
  const canReadPrompts = user.permissions.includes("prompts:read");

  function update<K extends keyof TraceFilters>(field: K, value: TraceFilters[K]) {
    setFilters((current) => ({ ...current, [field]: value }));
    setFormError("");
  }

  function apply(next: TraceFilters) {
    const built = buildQuery(next, new Date());
    if ("error" in built) {
      setFormError(built.error);
      return;
    }
    setFormError("");
    window.history.replaceState(null, "", `/admin/traces${filtersToUrl(next)}`);
    setRemote({ state: "loading" });
    setApplied({ ...next });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    apply(filters);
  }

  return (
    <>
      <PageHeader section="Observability" title="Traces"
        description="Find any assistant or playground execution and see what happened, step by step. Only execution metadata is shown; message content is never recorded." />
      <ReferenceLookup />
      <Card>
        <CardContent>
          <h2 className="mb-4 text-lg font-semibold">Filter executions</h2>
          <form className="space-y-4" onSubmit={submit} noValidate>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <Label htmlFor="trace-range">Time range</Label>
                <select id="trace-range" className={selectClass} value={filters.range}
                  onChange={(event) => update("range", event.target.value as TraceFilters["range"])}>
                  {timeRanges.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
                  <option value="custom">Custom range</option>
                </select>
              </div>
              {filters.range === "custom" && <>
                <div className="space-y-1.5">
                  <Label htmlFor="trace-from">From</Label>
                  <Input id="trace-from" type="datetime-local" step={1} value={filters.from}
                    onChange={(event) => update("from", event.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="trace-to">To</Label>
                  <Input id="trace-to" type="datetime-local" step={1} value={filters.to}
                    onChange={(event) => update("to", event.target.value)} />
                </div>
              </>}
              <div className="space-y-1.5">
                <Label htmlFor="trace-outcome">Outcome</Label>
                <select id="trace-outcome" className={selectClass} value={filters.outcome}
                  onChange={(event) => update("outcome", event.target.value as TraceFilters["outcome"])}>
                  <option value="">Any outcome</option>
                  <option value="failed">Failed</option>
                  <option value="succeeded">Succeeded</option>
                  <option value="unknown">Unknown</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-source">Execution source</Label>
                <select id="trace-source" className={selectClass} value={filters.source}
                  onChange={(event) => update("source", event.target.value as TraceFilters["source"])}>
                  <option value="">Any source</option>
                  <option value="employee_assistant">{sourceLabels.employee_assistant}</option>
                  <option value="admin_playground">{sourceLabels.admin_playground}</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-min">Minimum latency (ms)</Label>
                <Input id="trace-min" type="number" inputMode="numeric" min={0} max={3_600_000} step={1}
                  value={filters.minDuration} onChange={(event) => update("minDuration", event.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-max">Maximum latency (ms)</Label>
                <Input id="trace-max" type="number" inputMode="numeric" min={0} max={3_600_000} step={1}
                  value={filters.maxDuration} onChange={(event) => update("maxDuration", event.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-prompt">Prompt key</Label>
                <Input id="trace-prompt" maxLength={100} autoComplete="off" spellCheck={false}
                  list={canReadPrompts ? "trace-prompt-keys" : undefined} value={filters.promptKey}
                  onChange={(event) => update("promptKey", event.target.value)} />
                {canReadPrompts && <PromptKeyOptions />}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-prompt-version">Prompt version</Label>
                <Input id="trace-prompt-version" type="number" inputMode="numeric" min={1} step={1}
                  value={filters.promptVersion} onChange={(event) => update("promptVersion", event.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-config-version">Configuration version</Label>
                <Input id="trace-config-version" type="number" inputMode="numeric" min={1} step={1}
                  value={filters.configVersion} onChange={(event) => update("configVersion", event.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="trace-limit">Results</Label>
                <select id="trace-limit" className={selectClass} value={filters.limit}
                  onChange={(event) => update("limit", event.target.value as TraceFilters["limit"])}>
                  <option value="20">Up to 20</option>
                  <option value="50">Up to 50</option>
                </select>
              </div>
            </div>
            {formError && <p role="alert" className="text-sm font-medium text-destructive">{formError}</p>}
            <div className="flex flex-wrap gap-2">
              <Button><Search aria-hidden="true" /> Search</Button>
              <Button type="button" variant="outline" onClick={() => { setFilters(defaultFilters); apply(defaultFilters); }}>
                <RotateCcw aria-hidden="true" /> Reset filters
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
      <section aria-labelledby="trace-results" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="trace-results" className="text-lg font-semibold">Executions</h2>
          <Button variant="ghost" size="sm" disabled={remote.state === "loading"} onClick={retry}>
            <RefreshCw aria-hidden="true" /> Refresh
          </Button>
        </div>
        <p className="text-sm text-muted-foreground">
          Search covers requests that reached the execution engine, over at most 7 days.
          If a request failed before reaching the engine, look it up by reference ID.
          Outcome and latency filters examine up to 200 traces.
        </p>
        {remote.state === "loading" && <Loading label="Searching traces…" />}
        {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
        {remote.state === "ready" && <>
          <p className="text-sm text-muted-foreground" role="status">
            Showing {remote.data.items.length} of {remote.data.examined} examined executions
            from <time dateTime={remote.data.window_start}>{formatMoment(remote.data.window_start)}</time> to{" "}
            <time dateTime={remote.data.window_end}>{formatMoment(remote.data.window_end)}</time>, newest first.
          </p>
          {remote.data.limited && (
            <p className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              More executions may match. Search examines a limited set of traces; narrow the time range or filter by source or version to reduce the candidates.
            </p>
          )}
          <Results result={remote.data} />
        </>}
      </section>
    </>
  );
}
