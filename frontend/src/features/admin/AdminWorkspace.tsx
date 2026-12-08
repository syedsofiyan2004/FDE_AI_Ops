import { Activity, ArrowUpRight, ClipboardList, FilePenLine, FlaskConical, Layers3, LogOut, ShieldCheck, SlidersHorizontal, UsersRound } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AdminApiError, adminApi, type CurrentUser, type Permission } from "@/features/admin/api";
import { AccountsPage } from "@/features/admin/AccountsPage";
import { AuditPage } from "@/features/admin/AuditPage";
import { ConfigurationPage } from "@/features/admin/ConfigurationPage";
import { PlaygroundPage } from "@/features/admin/PlaygroundPage";
import { PromptDetailPage, PromptListPage } from "@/features/admin/PromptsPage";
import { TraceDetailPage } from "@/features/admin/TraceDetailPage";
import { TracesPage } from "@/features/admin/TracesPage";
import { Loading, PageHeader, Problem } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";
import { cn } from "@/lib/utils";

const navigation = [
  { slug: "prompts", name: "Prompts", permission: "prompts:read", icon: FilePenLine },
  { slug: "configuration", name: "Configuration", permission: "config:read", icon: SlidersHorizontal },
  { slug: "playground", name: "Playground", permission: "playground:run", icon: FlaskConical },
  { slug: "traces", name: "Traces", permission: "traces:read", icon: Activity },
  { slug: "audit", name: "Audit history", permission: "audit:read", icon: ClipboardList },
  { slug: "users", name: "User access", permission: "users:manage", icon: UsersRound },
] as const satisfies readonly { slug: string; name: string; permission: Permission; icon: typeof FilePenLine }[];

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
        <Layers3 size={21} aria-hidden="true" />
      </span>
      <div>
        <p className="text-sm font-semibold">AI Operations Hub</p>
        <p className="text-xs text-muted-foreground">Administration</p>
      </div>
    </div>
  );
}

function SignIn({ onSignedIn }: { onSignedIn: (user: CurrentUser) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await adminApi.login(username, password));
    } catch (failure) {
      setError(failure);
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-dvh lg:grid-cols-[minmax(20rem,0.8fr)_1fr]">
      <div className="flex flex-col justify-between gap-10 border-b bg-card px-8 py-8 lg:border-r lg:border-b-0 lg:p-12">
        <Brand />
        <div className="max-w-md space-y-3">
          <p className="text-xs font-semibold tracking-widest text-primary uppercase">Customer workspace</p>
          <p className="text-3xl font-semibold tracking-tight lg:text-5xl">Manage your assistant.</p>
          <p className="text-sm leading-6 text-muted-foreground">
            Review prompt history, publish changes, and manage access to the workspace.
          </p>
        </div>
        <Button asChild variant="outline" className="w-fit">
          <a href="/">Employee assistant <ArrowUpRight aria-hidden="true" /></a>
        </Button>
      </div>
      <div className="grid place-items-center px-6 py-10">
        <Card className="w-full max-w-md gap-0">
          <CardContent>
            <ShieldCheck className="mb-4 size-7 text-primary" aria-hidden="true" />
            <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
            <p className="mt-1 mb-6 text-sm text-muted-foreground">Use your local administrator account.</p>
            <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
              {error !== null && <Problem error={error} />}
              <div className="space-y-2">
                <Label htmlFor="admin-username">Username</Label>
                <Input id="admin-username" autoComplete="username" required maxLength={64}
                  value={username} onChange={(event) => setUsername(event.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="admin-password">Password</Label>
                <Input id="admin-password" type="password" autoComplete="current-password" required
                  maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} />
              </div>
              <Button className="w-full" disabled={busy || !username.trim() || !password}>
                {busy ? "Signing in…" : "Sign in"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}

export function AdminWorkspace() {
  const { remote, retry, setRemote } = useRemote(adminApi.me);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<unknown>(null);
  const [, , section, key] = window.location.pathname.split("/");

  async function signOut() {
    setLogoutError(null);
    setLoggingOut(true);
    try {
      await adminApi.logout();
      retry();
    } catch (failure) {
      if (failure instanceof AdminApiError && failure.status === 401) retry();
      else setLogoutError(failure);
    } finally {
      setLoggingOut(false);
    }
  }

  if (remote.state !== "ready") {
    const showSignIn = remote.state === "error" && remote.error instanceof AdminApiError
      && remote.error.status === 401;
    return (
      <div className="admin-surface min-h-dvh bg-background text-foreground">
        {showSignIn ? <SignIn onSignedIn={(data) => setRemote({ state: "ready", data })} /> :
          <div className="mx-auto max-w-lg p-6 pt-16">
            {remote.state === "loading" ? <Loading label="Checking your session…" /> :
              <Problem error={remote.error} retry={retry} />}
          </div>}
      </div>
    );
  }

  const user = remote.data;
  const visible = navigation.filter(({ permission }) => user.permissions.includes(permission));
  const selected = section || visible[0]?.slug;
  const allowed = visible.some(({ slug }) => slug === selected);
  let page = <PageHeader section="Workspace" title="No section available"
    description="Choose an available section or ask an administrator to review your access." />;
  if (allowed) {
    switch (selected) {
      case "prompts": page = key ? <PromptDetailPage promptKey={key} user={user} /> : <PromptListPage user={user} />; break;
      case "configuration": page = <ConfigurationPage canWrite={user.permissions.includes("config:write")} />; break;
      case "playground": page = <PlaygroundPage canInspectTraces={user.permissions.includes("traces:read")} />; break;
      case "traces": page = key ? <TraceDetailPage traceId={key} user={user} /> : <TracesPage user={user} />; break;
      case "audit": page = <AuditPage user={user} />; break;
      case "users": page = <AccountsPage user={user} />; break;
    }
  }

  return (
    <div className="admin-surface min-h-dvh bg-background text-foreground">
      <a href="#workspace" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3">
        Skip to content
      </a>
      <div className="min-h-dvh lg:grid lg:grid-cols-[14.5rem_minmax(0,1fr)]">
        <aside className="flex min-w-0 flex-col gap-5 border-b bg-card px-5 py-5 lg:sticky lg:top-0 lg:h-dvh lg:border-r lg:border-b-0">
          <Brand />
          {visible.length > 0 && (
            <nav aria-label="Workspace sections" className="flex flex-wrap gap-1 lg:mt-4 lg:flex-col">
              {visible.map(({ slug, name, icon: Icon }) => (
                <a key={slug} href={`/admin/${slug}`} aria-current={selected === slug ? "page" : undefined}
                  className={cn("flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring",
                    selected === slug ? "bg-secondary text-secondary-foreground" : "text-muted-foreground")}>
                  <Icon className="size-4" aria-hidden="true" /> {name}
                </a>
              ))}
            </nav>
          )}
          <div className="lg:mt-auto">
            <Button asChild variant="ghost" size="sm">
              <a href="/">Employee assistant <ArrowUpRight aria-hidden="true" /></a>
            </Button>
          </div>
        </aside>
        <div className="min-w-0">
          <header className="flex items-center justify-between gap-4 border-b bg-card px-5 py-3 sm:px-8">
            <p className="text-sm font-medium text-muted-foreground">Customer admin workspace</p>
            <div className="flex min-w-0 items-center gap-3">
              <span className="hidden max-w-48 truncate text-sm font-medium sm:block">{user.display_name}</span>
              <Button variant="outline" size="sm" disabled={loggingOut} onClick={() => { void signOut(); }}>
                <LogOut aria-hidden="true" /> {loggingOut ? "Signing out…" : "Sign out"}
              </Button>
            </div>
          </header>
          <main id="workspace" className="mx-auto w-full max-w-7xl space-y-6 p-5 sm:p-8 lg:p-10">
            {logoutError !== null && <Problem error={logoutError} />}
            {page}
          </main>
        </div>
      </div>
    </div>
  );
}
