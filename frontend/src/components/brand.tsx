import { BrainCircuit } from "lucide-react";

import { cn } from "@/lib/utils";

export const PRODUCT_NAME = "AI Operations Hub";
export const PRODUCT_SUBTITLE = "Self-Serve Customer Admin Portal";

/** The AI Operations Hub mark shared by the admin workspace and the reference application. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span className={cn("grid size-10 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground", className)}>
      <BrainCircuit className="size-5" aria-hidden="true" />
    </span>
  );
}
