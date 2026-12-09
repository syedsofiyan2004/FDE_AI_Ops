import { CircleAlert, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { AdminApiError } from "@/features/admin/api";
import { cn } from "@/lib/utils";

export const selectClass = "h-10 w-full rounded-md border border-input bg-card px-3 text-sm transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50";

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
    <p className="flex items-center gap-2 rounded-xl border bg-card p-5 text-sm text-muted-foreground" role="status">
      <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" />
      {label}
    </p>
  );
}

export function PageHeader({ section, title, description, actions }: {
  section: string; title: string; description: string; actions?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <p className="text-xs font-semibold tracking-widest text-primary uppercase">{section}</p>
        <h1 className="mt-1.5 text-2xl font-semibold tracking-tight sm:text-3xl">{title}</h1>
        <p className="mt-1.5 max-w-3xl text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      {actions}
    </header>
  );
}

/** Label/value tiles for settings and timings. Long values wrap instead of clipping. */
export function Facts({ items, columns = 2, className }: {
  items: readonly (readonly [string, ReactNode])[]; columns?: 2 | 3; className?: string;
}) {
  return (
    <dl className={cn("grid gap-2", columns === 3 ? "grid-cols-2 sm:grid-cols-3" : "sm:grid-cols-2", className)}>
      {items.map(([label, value]) => (
        <div key={label} className="min-w-0 rounded-md bg-muted px-3 py-2">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="text-sm font-medium break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
