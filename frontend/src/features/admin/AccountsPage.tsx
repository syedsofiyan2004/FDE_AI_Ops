import { KeyRound } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import { adminApi, type Account, type Accounts, type Bundle, type CurrentUser, type Permission } from "@/features/admin/api";
import { Loading, PageHeader, Problem } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";

/** The union of the permissions granted by the given bundles, which is how the server combines them. */
function effectivePermissions(bundles: readonly Bundle[], options: Accounts["bundles"]): Permission[] {
  return [...new Set(options.filter((option) => bundles.includes(option.id)).flatMap((option) => option.permissions))].sort();
}

function EditAccess({ account, options, self, close, saved }: {
  account: Account; options: Accounts["bundles"]; self: boolean; close: () => void; saved: (account: Account) => void;
}) {
  const [bundles, setBundles] = useState<Bundle[]>(account.bundles);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const changed = bundles.length !== account.bundles.length || bundles.some((bundle) => !account.bundles.includes(bundle));
  const resulting = effectivePermissions(bundles, options);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !changed) return;
    setBusy(true);
    setError(null);
    try {
      saved(await adminApi.assignBundles(account.id, bundles));
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) close(); }}
      title={`Edit access for ${account.display_name}`}
      description="An account receives the combined permissions from all selected bundles.">
      <form className="space-y-4" onSubmit={(event) => { void submit(event); }}>
        {error !== null && <Problem error={error} />}
        {self && (
          <Notice tone="warning">
            <p>You are editing your own account. Saving reloads the workspace with your new access, and the server keeps at least one active administrator.</p>
          </Notice>
        )}
        <fieldset className="space-y-2" disabled={busy}>
          <legend className="mb-2 text-sm font-semibold">Permission bundles</legend>
          {options.map((option) => (
            <label key={option.id} className="flex items-start gap-3 rounded-md border p-3 transition-colors duration-150 hover:bg-muted/60">
              <input type="checkbox" className="mt-1 size-4 shrink-0 accent-primary focus-visible:ring-2 focus-visible:ring-ring"
                checked={bundles.includes(option.id)} onChange={(event) => {
                  const checked = event.target.checked;
                  setBundles((current) => checked ? [...current, option.id] : current.filter((value) => value !== option.id));
                }} />
              <span className="min-w-0">
                <span className="block text-sm font-medium">{option.label}</span>
                <span className="block text-xs leading-5 break-words text-muted-foreground">{option.permissions.join(" · ")}</span>
              </span>
            </label>
          ))}
        </fieldset>
        <div className="rounded-md border bg-muted/60 p-3 text-sm">
          <p className="font-medium">After saving: {resulting.length} {resulting.length === 1 ? "permission" : "permissions"}</p>
          <p className="mt-1 text-xs break-words text-muted-foreground">{resulting.length ? resulting.join(" · ") : "No access. The account can sign in but sees no sections."}</p>
          <p className="mt-2 text-xs text-muted-foreground">The change applies from this account’s next request. It is recorded in the audit history.</p>
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={close}>Cancel</Button>
          <Button disabled={busy || !changed}>{busy ? "Saving…" : "Save access"}</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function AccountsPage({ user }: { user: CurrentUser }) {
  const { remote, retry, setRemote } = useRemote(adminApi.accounts);
  const [editing, setEditing] = useState<Account | null>(null);
  const [notice, setNotice] = useState("");

  function saved(account: Account) {
    if (remote.state !== "ready") return;
    if (user.id === account.id) {
      window.location.assign("/admin");
      return;
    }
    setRemote({ state: "ready", data: {
      ...remote.data, users: remote.data.users.map((existing) => existing.id === account.id ? account : existing),
    } });
    setEditing(null);
    setNotice(`Permissions updated for ${account.display_name}.`);
  }

  return (
    <>
      <PageHeader section="Govern" title="Access Management"
        description="Manage customer permissions: review local accounts and what each can do, and assign the role bundles that match each person’s responsibilities." />
      <Notice tone="info">
        <p>Accounts are created from the command line on the host machine, as described in the operating runbook. This workspace has no sign-up, invitation or password-reset form; it only changes the bundles of existing accounts.</p>
      </Notice>
      {notice && <p role="status" className="rounded-md border border-success-border bg-success-soft p-3 text-sm text-success">{notice}</p>}
      {remote.state === "loading" && <Loading label="Loading local accounts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="gap-0 overflow-hidden py-0">
          {remote.data.users.length ? (
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Local accounts">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <caption className="sr-only">Local accounts and permission bundles</caption>
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>{["Account", "Bundles", "Effective permissions", "Status", "Actions"].map((label) =>
                    <th key={label} scope="col" className="px-4 py-2.5 font-semibold">{label}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {remote.data.users.map((account) => {
                    const permissions = effectivePermissions(account.bundles, remote.data.bundles);
                    return (
                      <tr key={account.id} className="align-top transition-colors duration-150 hover:bg-muted/50">
                        <td className="px-4 py-3">
                          <p className="font-semibold">{account.display_name}{user.id === account.id && " (you)"}</p>
                          <p className="mt-0.5 text-xs text-muted-foreground">{account.username}</p>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-1">
                            {!account.bundles.length && <span className="text-muted-foreground">No access assigned</span>}
                            {remote.data.bundles.filter((option) => account.bundles.includes(option.id)).map((option) =>
                              <StatusPill key={option.id} tone="info">{option.label}</StatusPill>)}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          {permissions.length ? (
                            <details className="text-xs">
                              <summary className="w-fit cursor-pointer rounded py-0.5 text-sm select-none">{permissions.length} {permissions.length === 1 ? "permission" : "permissions"}</summary>
                              <p className="mt-1 max-w-64 break-words text-muted-foreground">{permissions.join(" · ")}</p>
                            </details>
                          ) : <span className="text-muted-foreground">None</span>}
                        </td>
                        <td className="px-4 py-3">{account.disabled ? <StatusPill tone="danger">Disabled</StatusPill> : <StatusPill tone="success">Enabled</StatusPill>}</td>
                        <td className="px-4 py-3">
                          <Button variant="outline" size="sm" onClick={() => setEditing(account)}
                            aria-label={`Edit access for ${account.display_name}`}>
                            <KeyRound aria-hidden="true" /> Edit access
                          </Button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : <CardContent className="py-8 text-sm text-muted-foreground">No local accounts found.</CardContent>}
        </Card>
      )}
      {editing && remote.state === "ready" && <EditAccess account={editing} options={remote.data.bundles}
        self={user.id === editing.id} close={() => setEditing(null)} saved={saved} />}
    </>
  );
}
