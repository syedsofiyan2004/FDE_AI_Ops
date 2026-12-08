import { KeyRound } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { adminApi, type Account, type Accounts, type Bundle, type CurrentUser } from "@/features/admin/api";
import { Loading, PageHeader, Problem } from "@/features/admin/ui";
import { useRemote } from "@/features/admin/use-remote";

function EditAccess({ account, options, close, saved }: {
  account: Account; options: Accounts["bundles"]; close: () => void; saved: (account: Account) => void;
}) {
  const [bundles, setBundles] = useState<Bundle[]>(account.bundles);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const changed = bundles.length !== account.bundles.length || bundles.some((bundle) => !account.bundles.includes(bundle));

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
        <fieldset className="space-y-2" disabled={busy}>
          <legend className="mb-2 text-sm font-semibold">Permission bundles</legend>
          {options.map((option) => (
            <label key={option.id} className="flex items-start gap-3 rounded-md border p-3 hover:bg-muted/60">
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
      <PageHeader section="Access management" title="User access"
        description="Review local accounts and assign bundles that match each team's responsibilities." />
      {notice && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">{notice}</p>}
      {remote.state === "loading" && <Loading label="Loading local accounts…" />}
      {remote.state === "error" && <Problem error={remote.error} retry={retry} />}
      {remote.state === "ready" && (
        <Card className="gap-0 overflow-hidden py-0">
          {remote.data.users.length ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[32rem] text-left text-sm">
                <caption className="sr-only">Local accounts and permission bundles</caption>
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>{["Account", "Bundles", "Status", "Actions"].map((label) =>
                    <th key={label} scope="col" className="px-5 py-3 font-semibold">{label}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {remote.data.users.map((account) => (
                    <tr key={account.id}>
                      <td className="px-5 py-4">
                        <p className="font-semibold">{account.display_name}{user.id === account.id && " (you)"}</p>
                        <p className="mt-1 text-xs text-muted-foreground">{account.username}</p>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap gap-1">
                          {!account.bundles.length && <span className="text-muted-foreground">No access assigned</span>}
                          {remote.data.bundles.filter((option) => account.bundles.includes(option.id)).map((option) =>
                            <span key={option.id} className="rounded-full bg-secondary px-2 py-1 text-xs font-medium text-secondary-foreground">{option.label}</span>)}
                        </div>
                      </td>
                      <td className="px-5 py-4">{account.disabled ? "Disabled" : "Enabled"}</td>
                      <td className="px-5 py-4">
                        <Button variant="outline" size="sm" onClick={() => setEditing(account)}
                          aria-label={`Edit access for ${account.display_name}`}>
                          <KeyRound aria-hidden="true" /> Edit access
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <CardContent className="py-8 text-sm text-muted-foreground">No local accounts found.</CardContent>}
        </Card>
      )}
      {editing && remote.state === "ready" && <EditAccess account={editing} options={remote.data.bundles}
        close={() => setEditing(null)} saved={saved} />}
    </>
  );
}
