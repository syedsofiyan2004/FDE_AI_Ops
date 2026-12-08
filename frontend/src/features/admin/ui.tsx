import { CircleAlert, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { AdminApiError } from "@/features/admin/api";

export const selectClass = "h-10 w-full rounded-md border border-input bg-card px-3 text-sm focus-visible:outline-2 focus-visible:outline-ring";

export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  const info = error instanceof AdminApiError ? error : null;
  return (
    <Alert variant="destructive" role="alert">
      <CircleAlert aria-hidden="true" />
      <AlertTitle>{info?.message ?? "The request could not be completed."}</AlertTitle>
      <AlertDescription>
        {info?.traceId && <p>Reference ID <code className="break-all">{info.traceId}</code></p>}
        {retry && <Button variant="outline" size="sm" onClick={retry}>Try again</Button>}
      </AlertDescription>
    </Alert>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <p className="flex items-center gap-2 rounded-xl border bg-card p-6 text-sm text-muted-foreground" role="status">
      <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" />
      {label}
    </p>
  );
}

export function PageHeader({ section, title, description, actions }: {
  section: string; title: string; description: string; actions?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-5">
      <div>
        <p className="text-xs font-semibold tracking-widest text-primary uppercase">{section}</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      {actions}
    </header>
  );
}
