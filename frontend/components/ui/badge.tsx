import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";

import { cn } from "@/lib/utils";
import type { UserRole } from "@/types/api";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] leading-5 font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        default: "border-transparent bg-accent text-accent-foreground",
        muted: "border-border bg-muted text-muted-foreground",
        outline: "border-border bg-card text-muted-foreground",
        destructive: "border-transparent bg-destructive/10 text-destructive",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export function Badge({
  className,
  variant,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

const STATUS_TONES = {
  success: { dot: "bg-success", text: "text-success" },
  info: { dot: "bg-info", text: "text-info" },
  warning: { dot: "bg-warning", text: "text-warning" },
  danger: { dot: "bg-destructive", text: "text-destructive" },
  neutral: { dot: "bg-muted-foreground/50", text: "text-muted-foreground" },
} as const;

/** Small dot and coloured label, matching the reference status column. */
export function StatusBadge({
  tone = "neutral",
  children,
}: {
  tone?: keyof typeof STATUS_TONES;
  children: React.ReactNode;
}) {
  const style = STATUS_TONES[tone];

  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs font-medium", style.text)}>
      <span aria-hidden="true" className={cn("size-1.5 rounded-full", style.dot)} />
      {children}
    </span>
  );
}

/** Role pill. Neutral by default so the active nav stays the darkest element. */
export function RoleBadge({ role }: { role: UserRole }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-2 py-0.5 text-[11px] leading-5 font-medium text-muted-foreground capitalize">
      <span
        aria-hidden="true"
        className={cn(
          "size-1.5 rounded-full",
          role === "owner" ? "bg-foreground" : "bg-muted-foreground/50",
        )}
      />
      {role}
    </span>
  );
}
