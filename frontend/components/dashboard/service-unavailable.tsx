"use client";

import { RefreshCw, ServerCrash } from "lucide-react";

import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";

/** Full-page state shown when the backend cannot verify the session. */
export function ServiceUnavailable() {
  return (
    <main className="grid min-h-svh place-items-center px-6 py-16">
      <div className="w-full max-w-sm space-y-6 text-center">
        <Logo className="justify-center" />
        <div className="mx-auto grid size-10 place-items-center rounded-lg border border-border bg-muted/50 text-muted-foreground">
          <ServerCrash className="size-4" aria-hidden="true" />
        </div>
        <div className="space-y-1.5">
          <h1 className="text-base font-semibold tracking-tight">
            We cannot reach the workspace service
          </h1>
          <p className="text-[13px] leading-5 text-muted-foreground">
            Your session is still saved. Check that the ResolveAI API is
            running, then try again.
          </p>
        </div>
        <Button onClick={() => window.location.reload()} className="gap-2">
          <RefreshCw className="size-3.5" aria-hidden="true" />
          Try again
        </Button>
      </div>
    </main>
  );
}
