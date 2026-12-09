import {
  Activity, ArrowUpRight, ClipboardList, FilePenLine, FlaskConical, Layers3, LogOut, Menu, ShieldCheck,
  SlidersHorizontal, UsersRound, X,
} from "lucide-react";
import {
  useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent as ReactKeyboardEvent, type ReactNode,
} from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import {
  AdminApiError, SESSION_EXPIRED_EVENT, adminApi, type Bundle, type CurrentUser, type Permission,
} from "@/features/admin/api";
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

interface NavigationEntry {
  slug: string; name: string; permission: Permission; icon: typeof FilePenLine;
  group: "Manage" | "Investigate" | "Govern";
}

/** Sections in display order. Visibility mirrors server permissions; the API remains the authority. */
const navigation: readonly NavigationEntry[] = [
  { slug: "prompts", name: "Prompts", permission: "prompts:read", icon: FilePenLine, group: "Manage" },
  { slug: "playground", name: "Playground", permission: "playground:run", icon: FlaskConical, group: "Manage" },
  { slug: "configuration", name: "Configuration", permission: "config:read", icon: SlidersHorizontal, group: "Manage" },
  { slug: "traces", name: "Traces", permission: "traces:read", icon: Activity, group: "Investigate" },
  { slug: "audit", name: "Audit history", permission: "audit:read", icon: ClipboardList, group: "Govern" },
  { slug: "users", name: "User access", permission: "users:manage", icon: UsersRound, group: "Govern" },
];

const bundleLabels: Record<Bundle, string> = {
  support_analyst: "Support analyst", prompt_manager: "Prompt manager", auditor: "Auditor", administrator: "Administrator",
};

function roleSummary(user: CurrentUser): string {
  return user.bundles.length ? user.bundles.map((bundle) => bundleLabels[bundle]).join(" · ") : "No access assigned";
}

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
        <Layers3 size={21} aria-hidden="true" />
      </span>
      <div>
        <p className="text-sm leading-tight font-semibold">AI Operations Hub</p>
        <p className="text-xs text-muted-foreground">Administration</p>
      </div>
    </div>
  );
}

function SignIn({ onSignedIn, expired }: { onSignedIn: (user: CurrentUser) => void; expired: boolean }) {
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
          <p className="text-3xl font-semibold tracking-tight lg:text-4xl">Operate your AI assistant yourself.</p>
          <p className="text-sm leading-6 text-muted-foreground">
            Investigate a reference ID, review exact prompt and configuration versions, test safely, recover a
            working setting and check the audit trail.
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
            <p className="mt-1 mb-6 text-sm text-muted-foreground">Use your local workspace account.</p>
            <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
              {expired && error === null && (
                <Notice tone="warning" title="Your session has ended">
                  <p>Sign in again to continue. Any change you had not yet saved was not kept.</p>
                </Notice>
              )}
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

function NavLinks({ entries, selected }: { entries: readonly NavigationEntry[]; selected: string | undefined }) {
  const groups = (["Manage", "Investigate", "Govern"] as const)
    .map((group) => ({ group, items: entries.filter((entry) => entry.group === group) }))
    .filter(({ items }) => items.length > 0);
  return (
    <nav aria-label="Workspace sections" className="flex flex-col gap-5">
      {groups.map(({ group, items }) => (
        <div key={group}>
          <p className="px-3 pb-1.5 text-[0.6875rem] font-semibold tracking-widest text-muted-foreground uppercase">{group}</p>
          <ul className="space-y-0.5">
            {items.map(({ slug, name, icon: Icon }) => (
              <li key={slug}>
                <a href={`/admin/${slug}`} aria-current={selected === slug ? "page" : undefined}
                  className={cn(
                    "relative flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors duration-150 before:absolute before:inset-y-1.5 before:left-0 before:w-0.5 before:origin-center before:scale-y-0 before:rounded-full before:bg-primary before:transition-transform before:duration-150",
                    selected === slug
                      ? "bg-secondary text-secondary-foreground before:scale-y-100"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground")}>
                  <Icon className="size-4" aria-hidden="true" /> {name}
                </a>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function SidebarFooter() {
  return (
    <div className="space-y-2 border-t pt-4">
      <Button asChild variant="ghost" size="sm" className="-ml-2 w-fit">
        <a href="/">Employee assistant <ArrowUpRight aria-hidden="true" /></a>
      </Button>
      <p className="text-xs text-muted-foreground">Local environment · synthetic data only</p>
    </div>
  );
}

/** Narrow screens: a modal drawer. The rest of the page is `inert` while it is open, so no focus trap library is needed. */
function MobileMenu({ entries, selected, close }: {
  entries: readonly NavigationEntry[]; selected: string | undefined; close: () => void;
}) {
  const drawer = useRef<HTMLDivElement>(null);
  useEffect(() => {
    drawer.current?.querySelector<HTMLElement>("a, button")?.focus();
  }, []);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") close(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [close]);

  /** Wrap Tab and Shift+Tab inside the drawer, as the modal dialog pattern expects. */
  function keepFocusInside(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (event.key !== "Tab") return;
    const items = [...event.currentTarget.querySelectorAll<HTMLElement>("a[href], button:not([disabled])")];
    const first = items[0];
    const last = items.at(-1);
    if (!first || !last) return;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="fixed inset-0 z-40 lg:hidden">
      <div aria-hidden="true" className="absolute inset-0 bg-slate-950/40 motion-safe:animate-in motion-safe:fade-in motion-safe:duration-150" onClick={close} />
      <div ref={drawer} role="dialog" aria-modal="true" aria-label="Workspace menu" onKeyDown={keepFocusInside}
        className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col gap-5 overflow-y-auto border-r bg-card px-4 py-4 shadow-xl motion-safe:animate-in motion-safe:slide-in-from-left motion-safe:duration-150">
        <div className="flex items-start justify-between gap-2">
          <Brand />
          <Button variant="ghost" size="icon" aria-label="Close menu" onClick={close}><X aria-hidden="true" /></Button>
        </div>
        <NavLinks entries={entries} selected={selected} />
        <div className="mt-auto"><SidebarFooter /></div>
      </div>
    </div>
  );
}

function Breadcrumb({ section, detail }: { section: string | undefined; detail: string | undefined }) {
  const parts = [section, detail].filter((part): part is string => Boolean(part));
  return (
    <nav aria-label="Breadcrumb" className="min-w-0">
      <ol className="flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
        <li className="hidden shrink-0 sm:block">Customer admin workspace</li>
        {parts.map((part, index) => (
          <li key={part} className="flex min-w-0 items-center gap-1.5">
            <span aria-hidden="true" className={cn("text-border", index === 0 && "hidden sm:inline")}>/</span>
            <span className={cn("truncate", index === parts.length - 1 && "font-medium text-foreground")}
              aria-current={index === parts.length - 1 ? "page" : undefined}>{part}</span>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function readable(segment: string): string {
  try { return decodeURIComponent(segment); } catch { return segment; }
}

function Unavailable({ title, description, first }: { title: string; description: string; first: NavigationEntry | undefined }) {
  return (
    <PageHeader section="Workspace" title={title} description={description}
      actions={first && <Button asChild variant="outline"><a href={`/admin/${first.slug}`}>Open {first.name}</a></Button>} />
  );
}

export function AdminWorkspace() {
  const { remote, retry, setRemote } = useRemote(adminApi.me);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<unknown>(null);
  const [expired, setExpired] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const [, , section, key] = window.location.pathname.split("/");

  useEffect(() => {
    let name = "Sign in";
    if (remote.state === "ready") {
      const permitted = navigation.filter(({ permission }) => remote.data.permissions.includes(permission));
      name = permitted.find(({ slug }) => slug === (section || permitted[0]?.slug))?.name ?? "Workspace";
    }
    document.title = `${name} · AI Operations Hub`;
  }, [remote, section]);

  useEffect(() => {
    const onExpired = () => { setExpired(true); retry(); };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, [retry]);

  useEffect(() => {
    if (!menuOpen || typeof window.matchMedia !== "function") return;
    const wide = window.matchMedia("(min-width: 1024px)");
    const onChange = () => { if (wide.matches) setMenuOpen(false); };
    wide.addEventListener("change", onChange);
    return () => wide.removeEventListener("change", onChange);
  }, [menuOpen]);

  const closeMenu = useCallback(() => setMenuOpen(false), []);
  const menuWasOpen = useRef(false);
  useEffect(() => {
    // Focus returns only after the page behind the drawer is no longer inert.
    if (menuOpen) menuWasOpen.current = true;
    else if (menuWasOpen.current) {
      menuWasOpen.current = false;
      menuButton.current?.focus();
    }
  }, [menuOpen]);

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
        {showSignIn ? <SignIn expired={expired} onSignedIn={(data) => { setExpired(false); setRemote({ state: "ready", data }); }} /> :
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
  const entry = navigation.find(({ slug }) => slug === selected);
  const allowed = visible.some(({ slug }) => slug === selected);
  const first = visible[0];
  let page: ReactNode;
  if (!selected) {
    page = <Unavailable title="No section available" first={undefined}
      description="Your account has no permissions yet. Ask an administrator to review your access." />;
  } else if (!entry) {
    page = <Unavailable title="Page not found" first={first}
      description="This address is not part of the workspace." />;
  } else if (!allowed) {
    page = <Unavailable title="Access not available" first={first}
      description={`Your account does not include permission for ${entry.name}. Ask an administrator to review your access if you need it.`} />;
  } else {
    switch (selected) {
      case "prompts": page = key ? <PromptDetailPage promptKey={key} user={user} /> : <PromptListPage user={user} />; break;
      case "configuration": page = <ConfigurationPage canWrite={user.permissions.includes("config:write")} canReadAudit={user.permissions.includes("audit:read")} />; break;
      case "playground": page = <PlaygroundPage canInspectTraces={user.permissions.includes("traces:read")} canReadConfig={user.permissions.includes("config:read")} />; break;
      case "traces": page = key ? <TraceDetailPage traceId={key} user={user} /> : <TracesPage user={user} />; break;
      case "audit": page = <AuditPage user={user} />; break;
      case "users": page = <AccountsPage user={user} />; break;
      default: page = null;
    }
  }
  const crumbDetail = allowed && key ? (selected === "traces" ? `${key.slice(0, 8)}…` : readable(key)) : undefined;
  const activeSlug = allowed ? selected : undefined;

  return (
    <div className="admin-surface min-h-dvh bg-background text-foreground">
      <a href="#workspace" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-card focus:px-4 focus:py-2 focus:shadow-lg">
        Skip to content
      </a>
      <div inert={menuOpen} className="min-h-dvh lg:grid lg:grid-cols-[14.5rem_minmax(0,1fr)]">
        <aside className="hidden min-w-0 flex-col gap-6 border-r bg-card px-4 py-5 lg:sticky lg:top-0 lg:flex lg:h-dvh lg:overflow-y-auto">
          <Brand />
          {visible.length > 0 && <NavLinks entries={visible} selected={activeSlug} />}
          <div className="mt-auto"><SidebarFooter /></div>
        </aside>
        <div className="min-w-0">
          <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b bg-card/95 px-4 py-2.5 backdrop-blur sm:px-6 lg:static">
            <div className="flex min-w-0 items-center gap-2">
              <Button ref={menuButton} variant="outline" size="icon" className="lg:hidden" aria-label="Open menu"
                aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}>
                <Menu aria-hidden="true" />
              </Button>
              <Breadcrumb section={entry && allowed ? entry.name : undefined} detail={crumbDetail} />
            </div>
            <div className="flex min-w-0 shrink-0 items-center gap-2 sm:gap-3">
              <StatusPill tone="info" className="hidden max-w-56 truncate sm:inline-flex">{roleSummary(user)}</StatusPill>
              <span className="hidden max-w-44 truncate text-sm font-medium md:block">{user.display_name}</span>
              <Button variant="outline" size="sm" disabled={loggingOut} onClick={() => { void signOut(); }}>
                <LogOut aria-hidden="true" /> {loggingOut ? "Signing out…" : "Sign out"}
              </Button>
            </div>
          </header>
          <main id="workspace" tabIndex={-1} className="mx-auto w-full max-w-[84rem] space-y-5 p-4 outline-none sm:p-6 lg:px-8 lg:py-7">
            {logoutError !== null && <Problem error={logoutError} />}
            {page}
          </main>
        </div>
      </div>
      {menuOpen && <MobileMenu entries={visible} selected={activeSlug} close={closeMenu} />}
    </div>
  );
}
