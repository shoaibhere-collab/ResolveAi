import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Empty state used inside workspace panels.
 * `compact` keeps the same structure small enough for a list column.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  compact = false,
  className,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
  compact?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center text-center",
        compact ? "px-2 py-10" : "px-6 py-14 sm:py-16",
        className,
      )}
    >
      <span
        className={cn(
          "grid place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground",
          compact ? "size-9" : "size-10",
        )}
      >
        <Icon className={compact ? "size-4" : "size-[18px]"} aria-hidden="true" />
      </span>
      <p
        className={cn(
          "font-medium text-foreground",
          compact ? "mt-3 text-[13px]" : "mt-3.5 text-sm",
        )}
      >
        {title}
      </p>
      <p
        className={cn(
          "max-w-sm leading-5 text-muted-foreground",
          compact ? "mt-1 text-xs" : "mt-1.5 text-[13px]",
        )}
      >
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
