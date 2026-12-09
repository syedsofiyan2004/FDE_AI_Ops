import { CircleAlert, Info, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { Tone } from "@/components/ui/status-pill";

const variants = { success: "success", warning: "warning", danger: "destructive", info: "info", neutral: "default" } as const;
const icons = { success: Info, warning: TriangleAlert, danger: CircleAlert, info: Info, neutral: Info } as const;

/** A static, non-urgent message. It is a `note`, not an `alert`, so it never interrupts assistive technology. */
export function Notice({ tone = "info", title, children, className }: {
  tone?: Tone; title?: string; children?: ReactNode; className?: string;
}) {
  const Icon = icons[tone];
  return (
    <Alert role="note" variant={variants[tone]} className={className}>
      <Icon aria-hidden="true" />
      {title && <AlertTitle>{title}</AlertTitle>}
      {children && <AlertDescription>{children}</AlertDescription>}
    </Alert>
  );
}
