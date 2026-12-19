import type { ReactNode } from "react";

/** Consistent title block at the top of every dashboard page. */
export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-col gap-3 sm:mb-7 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
      <div className="min-w-0 space-y-1.5">
        <h1 className="text-[24px] leading-8 font-semibold tracking-[-0.03em] text-foreground sm:text-[26px] sm:leading-9">
          {title}
        </h1>
        <p className="max-w-xl text-[13px] leading-5 text-muted-foreground">
          {description}
        </p>
      </div>
      {actions && (
        <div className="flex shrink-0 items-center gap-2 sm:pt-1">{actions}</div>
      )}
    </header>
  );
}
