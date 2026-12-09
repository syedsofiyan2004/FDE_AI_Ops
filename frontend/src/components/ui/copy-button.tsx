import { Copy, CopyCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * Copies a reference ID. Feedback is a polite live region (deliberately not a `status` role, so it cannot be
 * mistaken for a page-level notice) plus a visible label change.
 */
export function CopyButton({ value, label = "Copy reference ID", copiedMessage = "Reference ID copied.", size = "sm" }: {
  value: string; label?: string; copiedMessage?: string; size?: "sm" | "default";
}) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setState("copied");
    } catch {
      setState("failed");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setState("idle"), 3000);
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Button type="button" variant="outline" size={size} aria-label={label} onClick={() => { void copy(); }}>
        {state === "copied" ? <CopyCheck aria-hidden="true" /> : <Copy aria-hidden="true" />}
        {state === "copied" ? "Copied" : "Copy"}
      </Button>
      <span aria-live="polite" className={cn("text-xs", state === "failed" ? "text-destructive" : "sr-only")}>
        {state === "copied" ? copiedMessage : state === "failed" ? "Copy is not available here. Select the ID and copy it manually." : ""}
      </span>
    </span>
  );
}
