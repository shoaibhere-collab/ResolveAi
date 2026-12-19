import type * as React from "react";

import { cn } from "@/lib/utils";

export function Input({ className, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      className={cn(
        "flex h-10 w-full rounded-xl border border-input bg-card px-3 py-1.5 text-[13px] text-foreground",
        "shadow-[inset_0_1px_2px_rgba(16,16,20,0.03)] transition-colors outline-none",
        "placeholder:text-muted-foreground/60 hover:border-foreground/25",
        "focus-visible:border-foreground/40 focus-visible:ring-2 focus-visible:ring-ring/15",
        "disabled:cursor-not-allowed disabled:bg-muted/50 disabled:opacity-70",
        "aria-[invalid=true]:border-destructive aria-[invalid=true]:focus-visible:ring-destructive/15",
        className,
      )}
      {...props}
    />
  );
}
