import { Headset } from "lucide-react";

import { cn } from "@/lib/utils";

/** The ResolveIT mark shared by the employee assistant and the admin centre. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span className={cn("grid size-10 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground", className)}>
      <Headset className="size-5" aria-hidden="true" />
    </span>
  );
}
