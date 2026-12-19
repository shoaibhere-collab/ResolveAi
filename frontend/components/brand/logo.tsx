import Link from "next/link";

import { cn } from "@/lib/utils";

/** Wordmark used on the auth screens and the dashboard sidebar. */
export function Logo({
  className,
  showText = true,
  href,
}: {
  className?: string;
  showText?: boolean;
  href?: string;
}) {
  const content = (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span className="grid size-8 shrink-0 place-items-center rounded-[10px] bg-primary text-primary-foreground">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="size-[18px]"
          aria-hidden="true"
        >
          <path d="M4.5 8a3 3 0 0 1 3-3h9a3 3 0 0 1 3 3v5.5a3 3 0 0 1-3 3H11l-4.4 3.2a.5.5 0 0 1-.8-.4v-2.8h-.3a1 1 0 0 1-1-1z" />
          <path d="m9 10.6 2.1 2.1 4-4" />
        </svg>
      </span>
      {showText && (
        <span className="text-[15px] font-semibold tracking-[-0.02em]">
          ResolveAI
        </span>
      )}
    </span>
  );

  if (href) {
    return (
      <Link
        href={href}
        aria-label="ResolveAI home"
        className="rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
      >
        {content}
      </Link>
    );
  }

  return content;
}
