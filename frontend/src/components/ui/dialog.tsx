import { X } from "lucide-react";
import { Dialog as Primitive } from "radix-ui";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

export function Dialog({
  open,
  onOpenChange,
  title,
  description,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      <Primitive.Portal>
        <Primitive.Overlay className="fixed inset-0 z-40 bg-slate-950/45" />
        <Primitive.Content className="admin-surface fixed inset-x-4 top-1/2 z-50 mx-auto max-h-[85dvh] w-auto max-w-lg -translate-y-1/2 overflow-auto rounded-xl border bg-card p-6 text-foreground shadow-xl outline-none">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-1">
              <Primitive.Title className="text-xl font-semibold tracking-tight">{title}</Primitive.Title>
              <Primitive.Description className="text-sm leading-6 text-muted-foreground">
                {description}
              </Primitive.Description>
            </div>
            <Primitive.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close dialog">
                <X aria-hidden="true" />
              </Button>
            </Primitive.Close>
          </div>
          <div className="mt-5">{children}</div>
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
