"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";

/** Error boundary for unexpected dashboard render failures. */
export default function DashboardError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex flex-col items-center rounded-2xl border border-border bg-card px-6 py-16 text-center shadow-[0_1px_2px_rgba(16,16,20,0.03)]">
      <span className="grid size-10 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
        <AlertTriangle className="size-4" aria-hidden="true" />
      </span>
      <h1 className="mt-4 text-[15px] font-semibold tracking-tight">
        Something went wrong on this page
      </h1>
      <p className="mt-1.5 max-w-sm text-[13px] leading-5 text-muted-foreground">
        The page could not load. Your session is still signed in. Try the page
        again.
      </p>
      <Button onClick={reset} className="mt-5 gap-2">
        <RefreshCw className="size-3.5" aria-hidden="true" />
        Try again
      </Button>
    </div>
  );
}
