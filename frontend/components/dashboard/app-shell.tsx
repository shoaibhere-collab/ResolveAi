"use client";

import {
  ArrowUpRight,
  ChevronDown,
  LayoutGrid,
  Menu,
  Settings,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { Logo } from "@/components/brand/logo";
import { ThemeToggle } from "@/components/theme/theme-toggle";
import { RoleBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  canManageWorkspace,
  ROLE_LABELS,
} from "@/lib/permissions";
import { cn, initials } from "@/lib/utils";
import type { MeResponse } from "@/types/api";

import { GlobalSearch } from "./global-search";
import { LogoutButton } from "./logout-button";
import { navForRole } from "./nav-config";
import { NotificationsMenu } from "./notifications-menu";

function isActive(pathname: string, href: string): boolean {
  if (href === "/dashboard") return pathname === "/dashboard";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function NavLinks({
  role,
  pathname,
  onNavigate,
}: {
  role: MeResponse["role"];
  pathname: string;
  onNavigate?: () => void;
}) {
  const items = navForRole(role);

  return (
    <nav aria-label="Workspace" className="space-y-1">
      {items.map((item) => {
        const active = isActive(pathname, item.href);
        const Icon = item.icon;

        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "group flex h-9 items-center gap-3 rounded-[10px] px-3 text-[13px] transition-colors",
              "outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
              active
                ? "bg-primary font-medium text-primary-foreground"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            <Icon className="size-4 shrink-0" aria-hidden="true" />
            <span className="truncate">{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

function WorkspaceCard({ session }: { session: MeResponse }) {
  const manager = canManageWorkspace(session.role);

  return (
    <div className="rounded-2xl bg-primary p-4 text-primary-foreground">
      <span className="grid size-9 place-items-center rounded-xl bg-white/10 text-primary-foreground">
        <LayoutGrid className="size-4" aria-hidden="true" />
      </span>
      <p className="mt-3 truncate text-[13px] font-semibold">
        {session.company.name}
      </p>
      <p
        className="mt-1 truncate text-[11px] leading-4 text-primary-foreground/55"
        title={`${ROLE_LABELS[session.role]} access · /${session.company.slug}`}
      >
        {ROLE_LABELS[session.role]} access · /{session.company.slug}
      </p>
      <Link
        href={manager ? "/dashboard/settings" : "/dashboard/inbox"}
        className="mt-3.5 flex h-8 items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-white/10 text-xs font-medium text-primary-foreground transition-colors hover:bg-white/15"
      >
        {manager ? "Workspace settings" : "Open the inbox"}
        <ArrowUpRight className="size-3" aria-hidden="true" />
      </Link>
    </div>
  );
}

function UserMenu({ session }: { session: MeResponse }) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handlePointer(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }

    document.addEventListener("mousedown", handlePointer);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handlePointer);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="flex items-center gap-2.5 rounded-full py-1 pr-2 pl-1 text-left transition-colors outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/30"
      >
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent text-[11px] font-semibold text-foreground ring-1 ring-border">
          {initials(session.user.full_name) || "?"}
        </span>
        <span className="min-w-0">
          <span className="block max-w-44 truncate text-[13px] leading-4 font-medium">
            {session.user.full_name}
          </span>
          <span className="block max-w-44 truncate text-[11px] leading-4 text-muted-foreground">
            {session.user.email}
          </span>
        </span>
        <ChevronDown
          className={cn(
            "size-3.5 shrink-0 text-muted-foreground transition-transform",
            open && "rotate-180",
          )}
          aria-hidden="true"
        />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -4, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -4, scale: 0.98 }}
            transition={{ duration: 0.12, ease: "easeOut" }}
            className="absolute bottom-full left-0 z-50 mb-2 w-64 max-w-[calc(100vw-2rem)] origin-bottom-left overflow-hidden rounded-xl border border-border bg-card p-1 shadow-lg lg:top-full lg:right-0 lg:bottom-auto lg:left-auto lg:mt-2 lg:mb-0 lg:origin-top-right"
          >
            <div className="border-b border-border px-2.5 pt-1.5 pb-2.5">
              <p className="truncate text-[13px] font-medium">
                {session.user.full_name}
              </p>
              <p className="truncate text-xs text-muted-foreground">
                {session.user.email}
              </p>
              <div className="mt-2">
                <RoleBadge role={session.role} />
              </div>
            </div>

            {canManageWorkspace(session.role) && (
              <div className="py-1">
                <Link
                  href="/dashboard/settings"
                  role="menuitem"
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-[13px] text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                >
                  <Settings className="size-4" aria-hidden="true" />
                  Workspace settings
                </Link>
              </div>
            )}

            <div className="flex items-center justify-between border-t border-border px-2.5 py-1.5">
              <span className="text-[13px] text-muted-foreground">
                Appearance
              </span>
              <ThemeToggle />
            </div>

            <div className="border-t border-border pt-1">
              <LogoutButton />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AppShell({
  session,
  children,
}: {
  session: MeResponse;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (!sidebarOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [sidebarOpen]);

  return (
    <div className="min-h-svh bg-background lg:p-4">
      <div className="mx-auto flex min-h-svh w-full max-w-[1600px] bg-card lg:min-h-[calc(100svh-2rem)] lg:overflow-hidden lg:rounded-[22px] lg:border lg:border-border lg:shadow-[0_1px_2px_rgba(16,16,20,0.04),0_24px_60px_-32px_rgba(16,16,20,0.25)]">
        <aside className="hidden w-[240px] shrink-0 flex-col border-r border-border bg-card lg:flex">
          <div className="flex h-16 shrink-0 items-center px-5">
            <Logo href="/dashboard" />
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-3 pt-3">
            <NavLinks role={session.role} pathname={pathname} />
          </div>

          <div className="shrink-0 p-3">
            <WorkspaceCard session={session} />
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="hidden h-16 shrink-0 items-center gap-4 border-b border-border px-6 lg:flex">
            <GlobalSearch role={session.role} />
            <div className="ml-auto flex items-center gap-3">
              <NotificationsMenu />
              <span
                aria-hidden="true"
                className="h-6 w-px bg-border"
              />
              <UserMenu session={session} />
            </div>
          </header>

          <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center gap-2 border-b border-border bg-card/90 px-3 backdrop-blur-sm lg:hidden">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
              className="rounded-full"
            >
              <Menu className="size-5" aria-hidden="true" />
            </Button>
            <Logo href="/dashboard" />
            <div className="ml-auto flex items-center gap-1">
              <NotificationsMenu />
            </div>
          </header>

          <main className="flex-1 bg-muted/30 px-4 py-5 sm:px-6 sm:py-7 lg:px-8 lg:py-8">
            <motion.div
              key={pathname}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.18, ease: "easeOut" }}
              className="mx-auto w-full max-w-[1180px]"
            >
              {children}
            </motion.div>
          </main>
        </div>
      </div>

      <AnimatePresence>
        {sidebarOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              className="absolute inset-0 bg-black/40"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              onClick={() => setSidebarOpen(false)}
              aria-hidden="true"
            />
            <motion.aside
              className="absolute inset-y-0 left-0 flex w-[272px] flex-col border-r border-border bg-card"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "tween", duration: 0.2, ease: "easeOut" }}
              aria-label="Main navigation"
            >
              <div className="flex h-16 shrink-0 items-center justify-between pr-2 pl-5">
                <Logo href="/dashboard" />
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => setSidebarOpen(false)}
                  aria-label="Close menu"
                  className="rounded-full"
                >
                  <X className="size-5" aria-hidden="true" />
                </Button>
              </div>

              <div className="min-h-0 flex-1 overflow-y-auto px-3 pt-3">
                <NavLinks
                  role={session.role}
                  pathname={pathname}
                  onNavigate={() => setSidebarOpen(false)}
                />
              </div>

              <div className="shrink-0 space-y-2 p-3">
                <WorkspaceCard session={session} />
                <UserMenu session={session} />
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
