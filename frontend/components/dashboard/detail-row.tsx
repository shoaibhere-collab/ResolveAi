import type { ReactNode } from "react";

/** A label/value row used in workspace and account detail lists. */
export function DetailRow({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-12 flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
      <dt className="shrink-0 text-[13px] text-muted-foreground">{label}</dt>
      <dd className="flex min-w-0 items-center gap-2 text-[13px] font-medium sm:justify-end">
        {children}
      </dd>
    </div>
  );
}
