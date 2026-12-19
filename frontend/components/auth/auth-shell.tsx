import { Check } from "lucide-react";
import type { ReactNode } from "react";

import { Logo } from "@/components/brand/logo";
import { ThemeToggle } from "@/components/theme/theme-toggle";

const HIGHLIGHTS = [
  "One secure workspace per company",
  "Role-based access for every teammate",
  "A calm place to resolve customer issues",
];

/** Shared split layout for the login and signup pages. */
export function AuthShell({
  title,
  description,
  children,
  footer,
}: {
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <main className="min-h-svh bg-background p-3 sm:p-4 lg:p-8">
      <div className="mx-auto flex min-h-[calc(100svh-1.5rem)] w-full max-w-[1180px] flex-col overflow-hidden rounded-[22px] border border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.04),0_24px_60px_-32px_rgba(16,16,20,0.25)] sm:min-h-[calc(100svh-2rem)] lg:grid lg:min-h-[calc(100svh-4rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,480px)]">
        <section className="hidden flex-col justify-between border-r border-border bg-muted/40 p-10 lg:flex xl:p-12">
          <Logo href="/" />

          <div className="max-w-sm py-10">
            <p className="text-[10px] font-medium tracking-[0.1em] text-muted-foreground uppercase">
              The support console
            </p>
            <h1 className="mt-3 text-[32px] leading-[1.15] font-semibold tracking-[-0.035em] text-balance">
              Resolve more, with less noise.
            </h1>
            <p className="mt-3.5 max-w-xs text-[13px] leading-6 text-muted-foreground">
              ResolveAI brings conversations, knowledge and your team together in
              one secure workspace.
            </p>

            <ul className="mt-8 space-y-3 border-t border-border pt-7">
              {HIGHLIGHTS.map((item) => (
                <li
                  key={item}
                  className="flex items-center gap-2.5 text-[13px] text-muted-foreground"
                >
                  <span className="grid size-4.5 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
                    <Check className="size-2.5" aria-hidden="true" />
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>

          <p className="text-[11px] text-muted-foreground">
            © {new Date().getFullYear()} ResolveAI
          </p>
        </section>

        <section className="flex flex-1 flex-col lg:min-h-0">
          <header className="flex items-center justify-between px-5 py-5 sm:px-8 sm:py-6">
            <Logo href="/" className="lg:hidden" />
            <span className="hidden lg:block" />
            <ThemeToggle />
          </header>

          <div className="flex flex-1 items-center justify-center px-5 pt-2 pb-14 sm:px-8">
            <div className="w-full max-w-[360px]">
              <div className="mb-7 space-y-1.5">
                <h2 className="text-[24px] leading-8 font-semibold tracking-[-0.03em]">
                  {title}
                </h2>
                <p className="text-[13px] leading-5 text-muted-foreground">
                  {description}
                </p>
              </div>

              {children}

              {footer && (
                <div className="mt-6 text-center text-[13px] text-muted-foreground">
                  {footer}
                </div>
              )}

              <p className="mt-8 text-center text-[11px] text-muted-foreground lg:hidden">
                © {new Date().getFullYear()} ResolveAI
              </p>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
