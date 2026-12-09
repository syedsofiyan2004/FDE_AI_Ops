import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral";

const tones: Record<Tone, string> = {
  success: "border-success-border bg-success-soft text-success",
  warning: "border-warning-border bg-warning-soft text-warning",
  danger: "border-danger-border bg-danger-soft text-destructive",
  info: "border-info-border bg-info-soft text-secondary-foreground",
  neutral: "border-border bg-muted text-muted-foreground",
};

/** A compact status label. The text always says the status; colour only reinforces it. */
export function StatusPill({ tone = "neutral", className, children }: {
  tone?: Tone; className?: string; children: ReactNode;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap", tones[tone], className)}>
      {children}
    </span>
  );
}
