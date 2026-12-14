import {
  Activity, ArrowRight, ArrowUpRight, CircleCheck, CircleHelp, CircleX, ClipboardList, FilePenLine, FlaskConical,
  MessageSquareText, RefreshCw, Search, SlidersHorizontal, UsersRound, type LucideIcon,
} from "lucide-react";
import { useCallback, useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusPill } from "@/components/ui/status-pill";
import { adminApi, type AuditEvent, type CurrentUser, type Permission } from "@/features/admin/api";
import { formatMoment, normalizeReferenceId, tracePath } from "@/features/admin/trace-format";
import { Facts, Loading, PageHeader, Problem } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

type CheckStatus = "ok" | "failed" | "skipped";
interface Readiness { status: "ready" | "not_ready"; checks: Record<string, CheckStatus> }

const checkLabels: Record<string, string> = {
  database: "Database", ollama: "Local model service", bedrock: "Bedrock trial setup",
  model: "Configured model", active_prompt: "Active prompt",
};
const RECENT_EVENTS = 50;
const SHOWN_CHANGES = 5;
const changeActions: Record<string, string> = {
  "prompt.created": "Prompt created", "prompt.version_created": "Prompt draft saved", "prompt.published": "Prompt published",
  "prompt.rolled_back": "Prompt rolled back", "config.updated": "Runtime settings saved", "config.restored": "Runtime settings restored",
  "account.bundles_changed": "Access changed",
};

/** Readiness is public and unauthenticated; it reports check names only, never configuration values. */
async function readiness(): Promise<Readiness> {
  const response = await fetch("/api/v1/health/ready", { headers: { Accept: "application/json" }, cache: "no-store" });
  const body: unknown = await response.json().catch(() => null);
  if (typeof body !== "object" || body === null || !("checks" in body) || typeof body.checks !== "object" || body.checks === null) {
    throw new Error("Readiness could not be read.");
  }
  return { status: response.ok ? "ready" : "not_ready", checks: body.checks as Record<string, CheckStatus> };
}

function Panel({ title, description, children, className }: {
  title: string; description?: string; children: ReactNode; className?: string;
}) {
  return (
    <Card className={cn("gap-0", className)}>
      <CardContent className="flex h-full flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold">{title}</h2>
          {description && <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>}
        </div>
        {children}
      </CardContent>
    </Card>
  );
}

function CheckIcon({ status }: { status: CheckStatus }) {
  if (status === "ok") return <CircleCheck className="size-4 text-success" aria-hidden="true" />;
  if (status === "failed") return <CircleX className="size-4 text-destructive" aria-hidden="true" />;
  return <CircleHelp className="size-4 text-muted-foreground" aria-hidden="true" />;
}

function ReadinessPanel() {
  const { remote, retry } = useRemote(readiness);
  return (
    <Panel title="Service readiness" description="Checked live when this page loads.">
      {remote.state === "loading" && <Loading label="Checking readiness…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <>
          <StatusPill tone={remote.data.status === "ready" ? "success" : "danger"} className="w-fit">
            {remote.data.status === "ready" ? "Ready to execute" : "Not ready"}
          </StatusPill>
          <ul className="space-y-1.5 text-sm" aria-label="Readiness checks">
            {Object.entries(remote.data.checks).map(([name, status]) => (
              <li key={name} className="flex items-center gap-2">
                <CheckIcon status={status} />
                <span>{checkLabels[name] ?? name}</span>
                <span className="ml-auto text-xs text-muted-foreground">
                  {status === "ok" ? "OK" : status === "failed" ? "Failed" : "Not checked"}
                </span>
              </li>
            ))}
          </ul>
          <Button variant="outline" size="sm" className="mt-auto w-fit" onClick={retry}>
            <RefreshCw aria-hidden="true" /> Check again
          </Button>
        </>
      )}
    </Panel>
  );
}

function ReferencePromptPanel({ promptKey }: { promptKey: string }) {
  const load = useCallback(async () => (await adminApi.prompts()).find(({ key }) => key === promptKey) ?? null, [promptKey]);
  const { remote, retry } = useRemote(load);
  return (
    <Panel title="Reference application instructions" description="The prompt the reference application runs.">
      {remote.state === "loading" && <Loading label="Loading prompt…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (remote.data === null ? (
        <p className="text-sm text-muted-foreground">The configured prompt <code>{promptKey}</code> is not in the registry.</p>
      ) : (
        <>
          <div>
            <p className="font-semibold">{remote.data.name}</p>
            <p className="text-xs break-all text-muted-foreground">{remote.data.key}</p>
          </div>
          <Facts items={[
            ["Active version", remote.data.active_version === null ? "None" : `v${remote.data.active_version}`],
            ["Latest version", remote.data.latest_version === null ? "None" : `v${remote.data.latest_version}`],
          ]} />
          {remote.data.latest_version !== null && remote.data.latest_version !== remote.data.active_version && (
            <p className="text-xs text-muted-foreground">A newer saved version (v{remote.data.latest_version}) is not active.</p>
          )}
          <Button asChild variant="outline" size="sm" className="mt-auto w-fit">
            <a href={`/admin/prompts/${encodeURIComponent(remote.data.key)}`}>Open in Prompt Management <ArrowRight aria-hidden="true" /></a>
          </Button>
        </>
      ))}
    </Panel>
  );
}

function RuntimePanel() {
  const { remote, retry } = useRemote(adminApi.runtimeCurrent);
  return (
    <Panel title="Active runtime configuration" description="Applied to the next execution, with no restart.">
      {remote.state === "loading" && <Loading label="Loading configuration…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <>
          <p className="font-semibold">Version {remote.data.version}</p>
          <Facts items={[
            ["Model", remote.data.settings.model],
            ["Request timeout", `${remote.data.settings.timeout_seconds} s`],
            ["Maximum output tokens", remote.data.settings.max_output_tokens],
            ["Temperature", remote.data.settings.temperature ?? "Model default"],
          ]} />
          <Button asChild variant="outline" size="sm" className="mt-auto w-fit">
            <a href="/admin/configuration">Open Runtime Configuration <ArrowRight aria-hidden="true" /></a>
          </Button>
        </>
      )}
    </Panel>
  );
}

function ReferenceLookupPanel() {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reference = normalizeReferenceId(value);
    if (!reference) {
      setError("A reference ID has 32 characters, using the digits 0 to 9 and the letters a to f.");
      return;
    }
    window.location.assign(tracePath(reference));
  }
  return (
    <form onSubmit={submit} noValidate className="space-y-2">
      <Label htmlFor="overview-reference">Investigate a reference ID</Label>
      <div className="flex flex-wrap gap-2">
        <Input id="overview-reference" value={value} maxLength={64} autoComplete="off" spellCheck={false}
          aria-invalid={error ? true : undefined} aria-describedby="overview-reference-help"
          className="min-w-0 flex-1 font-mono" placeholder="32-character reference ID"
          onChange={(event) => { setValue(event.target.value); setError(""); }} />
        <Button type="submit"><Search aria-hidden="true" /> Open trace</Button>
      </div>
      <p id="overview-reference-help" className={cn("text-xs", error ? "text-destructive" : "text-muted-foreground")}>
        {error || "Every answer and error in the reference application shows its reference ID."}
      </p>
    </form>
  );
}

interface Task { label: string; detail: string; href: string; icon: LucideIcon; permission: Permission | null }

function tasks(promptKey: string | null): Task[] {
  const promptHref = promptKey ? `/admin/prompts/${encodeURIComponent(promptKey)}` : "/admin/prompts";
  return [
    { label: "Change AI instructions", detail: "Copy the active prompt to a draft and edit it", href: promptHref, icon: FilePenLine, permission: "prompts:write" },
    { label: "Test a draft before publishing", detail: "Run a saved version in the Playground", href: "/admin/playground", icon: FlaskConical, permission: "playground:run" },
    { label: "Change runtime settings", detail: "Model, timeout and output length", href: "/admin/configuration", icon: SlidersHorizontal, permission: "config:write" },
    { label: "Investigate failed executions", detail: "Failed executions in the last 24 hours", href: "/admin/traces?range=24h&outcome=failed", icon: Activity, permission: "traces:read" },
    { label: "Review recent changes", detail: "Who changed what, when and why", href: "/admin/audit", icon: ClipboardList, permission: "audit:read" },
    { label: "Manage access", detail: "Assign role bundles to accounts", href: "/admin/users", icon: UsersRound, permission: "users:manage" },
    { label: "Generate a genuine execution", detail: "Ask the reference application a question", href: "/reference", icon: MessageSquareText, permission: null },
  ];
}

function TaskList({ user, promptKey }: { user: CurrentUser; promptKey: string | null }) {
  const available = tasks(promptKey).filter(({ permission }) => permission === null || user.permissions.includes(permission));
  return (
    <ul className="divide-y" aria-label="Common tasks">
      {available.map(({ label, detail, href, icon: Icon }) => (
        <li key={label}>
          <a href={href} className="group flex items-center gap-3 rounded-md px-1 py-2.5 transition-colors duration-150 hover:bg-muted">
            <span className="grid size-8 shrink-0 place-items-center rounded-md bg-secondary text-secondary-foreground">
              <Icon className="size-4" aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium">{label}</span>
              <span className="block text-xs text-muted-foreground">{detail}</span>
            </span>
            {href.startsWith("/admin") ? <ArrowRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              : <ArrowUpRight className="size-4 text-muted-foreground" aria-hidden="true" />}
          </a>
        </li>
      ))}
    </ul>
  );
}

async function recentChanges(): Promise<AuditEvent[]> {
  const events = await adminApi.auditEvents(new URLSearchParams({ limit: String(RECENT_EVENTS) }));
  return events.filter(({ action }) => Object.hasOwn(changeActions, action)).slice(0, SHOWN_CHANGES);
}

function RecentChangesPanel() {
  const { remote, retry } = useRemote(recentChanges);
  return (
    <Panel title="Recent administrative changes"
      description={`Prompt, runtime and access changes among the ${RECENT_EVENTS} most recent audit events.`}>
      {remote.state === "loading" && <Loading label="Loading changes…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (remote.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">No prompt, runtime or access changes in that range.</p>
      ) : (
        <ul className="divide-y text-sm" aria-label="Recent administrative changes">
          {remote.data.map((event) => (
            <li key={event.id} className="py-2">
              <p className="font-medium">
                {changeActions[event.action]}
                {event.prompt && <span className="font-normal text-muted-foreground"> · {event.prompt.key}{event.prompt.version !== null && ` v${event.prompt.version}`}</span>}
              </p>
              <p className="text-xs text-muted-foreground">
                {event.actor_username ?? "System"} · <time dateTime={event.occurred_at}>{formatMoment(event.occurred_at)}</time>
                {event.change_note && <> · “{event.change_note}”</>}
              </p>
            </li>
          ))}
        </ul>
      ))}
      <Button asChild variant="outline" size="sm" className="mt-auto w-fit">
        <a href="/admin/audit">Open Change History <ArrowRight aria-hidden="true" /></a>
      </Button>
    </Panel>
  );
}

export function OverviewPage({ user }: { user: CurrentUser }) {
  const { remote: info } = useRemote(adminApi.workspace);
  const can = (permission: Permission) => user.permissions.includes(permission);
  const promptKey = info.state === "ready" ? info.data.reference_prompt_key : null;
  const research = info.state === "ready" && info.data.deployment_mode === "research";
  return (
    <>
      <PageHeader section="Workspace" title="Overview"
        description="Operate the AI application your organisation owns: change its instructions, test changes safely, investigate executions and manage runtime settings, without filing a ticket." />
      <div className="grid gap-4 lg:grid-cols-3">
        <ReadinessPanel />
        {can("prompts:read") && (promptKey ? <ReferencePromptPanel promptKey={promptKey} />
          : <Panel title="Reference application instructions">
            {info.state === "error" ? <Problem error={info.error} /> : <Loading label="Loading workspace…" />}
          </Panel>)}
        {can("config:read") && <RuntimePanel />}
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Panel title="Common tasks" description="Shortcuts to the operations your role allows.">
          {can("traces:read") && <ReferenceLookupPanel />}
          <TaskList user={user} promptKey={promptKey} />
        </Panel>
        <div className="grid gap-4">
          {can("audit:read") && <RecentChangesPanel />}
          <Panel title="Preview limitations">
            <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
              <li>{research ? "Research deployment mode: " : ""}no prompt and model combination is approved for unrestricted use.</li>
              <li>Runs on one local machine with synthetic data; it is not a production deployment.</li>
              <li>Accounts are created on the host by an operator; this workspace manages their access only.</li>
            </ul>
          </Panel>
        </div>
      </div>
    </>
  );
}
