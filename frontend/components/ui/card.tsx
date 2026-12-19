import type * as React from "react";

import { cn } from "@/lib/utils";

/** White surface panel used across the console. */
export function Card({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-border bg-card",
        "shadow-[0_1px_2px_rgba(16,16,20,0.03)]",
        className,
      )}
      {...props}
    />
  );
}

/** Header row for a card: title on the left, actions on the right. */
export function CardHeader({
  className,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "flex min-h-12 items-center justify-between gap-3 px-5 py-3",
        className,
      )}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: React.ComponentProps<"h2">) {
  return (
    <h2
      className={cn(
        "text-[13px] font-semibold tracking-[-0.01em] text-foreground",
        className,
      )}
      {...props}
    />
  );
}
