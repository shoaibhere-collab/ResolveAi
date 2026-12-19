"use client";

import { AlertTriangle, MessagesSquare, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import {
  fetchConversations,
  fetchMembers,
  inboxErrorMessage,
  STATUS_LABELS,
} from "@/lib/inbox-client";
import { cn, formatDateTime } from "@/lib/utils";
import type {
  ConversationRead,
  ConversationStatus,
  Page,
  UserRead,
} from "@/types/api";

const PAGE_SIZE = 20;

const COLUMNS = ["Customer", "Subject", "Status", "Last update"];

const STATUS_FILTERS: Array<{ value: ConversationStatus | "all"; label: string }> = [
  { value: "all", label: "All" },
  { value: "open", label: "Open" },
  { value: "pending", label: "Pending" },
  { value: "closed", label: "Closed" },
];

const STATUS_TONE: Record<
  ConversationStatus,
  "success" | "warning" | "neutral"
> = {
  open: "success",
  pending: "warning",
  closed: "neutral",
};

export function ConversationsView() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ConversationStatus | "all">(
    "all",
  );
  const [offset, setOffset] = useState(0);

  const [list, setList] = useState<Page<ConversationRead> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [members, setMembers] = useState<UserRead[]>([]);
  const appliedSearch = useRef("");

  useEffect(() => {
    const timer = setTimeout(() => {
      const next = searchInput.trim();
      if (next === appliedSearch.current) return;
      appliedSearch.current = next;
      setLoading(true);
      setError(null);
      setSearch(next);
      setOffset(0);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    const controller = new AbortController();

    fetchConversations(
      {
        status: statusFilter === "all" ? undefined : statusFilter,
        search: search || undefined,
        limit: PAGE_SIZE,
        offset,
      },
      controller.signal,
    )
      .then((page) => {
        setList(page);
        setLoading(false);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(inboxErrorMessage(cause));
        setLoading(false);
      });

    return () => controller.abort();
  }, [search, statusFilter, offset, reloadKey]);

  useEffect(() => {
    const controller = new AbortController();
    fetchMembers(controller.signal)
      .then((page) => setMembers(page.items))
      .catch(() => {
        // Names fall back to "Customer"; the table still works.
      });
    return () => controller.abort();
  }, []);

  function beginRequest() {
    setLoading(true);
    setError(null);
  }

  const memberById = useMemo(
    () => new Map(members.map((member) => [member.id, member])),
    [members],
  );

  function customerName(conversation: ConversationRead): string {
    return memberById.get(conversation.user_id)?.full_name ?? "Customer";
  }

  const total = list?.total ?? 0;
  const hasPrevious = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;
  const filtered = search !== "" || statusFilter !== "all";

  return (
    <section
      aria-labelledby="conversations-heading"
      className="overflow-hidden rounded-2xl border border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.03)]"
    >
      <header className="flex min-h-14 flex-wrap items-center justify-between gap-3 px-5 py-3">
        <div className="flex items-center gap-2.5">
          <h2
            id="conversations-heading"
            className="text-[13px] font-semibold tracking-[-0.01em]"
          >
            All conversations
          </h2>
          <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] tabular-nums text-muted-foreground">
            {total} total
          </span>
        </div>
        <a
          href="/dashboard/inbox"
          className="inline-flex h-8 items-center justify-center rounded-lg border border-border bg-card px-3 text-xs font-medium transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
        >
          Open inbox
        </a>
      </header>

      <div className="flex flex-wrap items-center gap-2 border-t border-border px-5 py-3">
        <Input
          type="search"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Search by subject"
          aria-label="Search conversations by subject"
          className="h-9 max-w-64 rounded-lg"
        />
        <div
          role="group"
          aria-label="Filter by status"
          className="flex flex-wrap gap-1"
        >
          {STATUS_FILTERS.map((filter) => (
            <button
              key={filter.value}
              type="button"
              onClick={() => {
                if (filter.value === statusFilter) return;
                beginRequest();
                setStatusFilter(filter.value);
                setOffset(0);
              }}
              aria-pressed={statusFilter === filter.value}
              className={cn(
                "rounded-md px-2 py-1.5 text-[11px] font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
                statusFilter === filter.value
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
              )}
            >
              {filter.label}
            </button>
          ))}
        </div>
      </div>

      <div className="hidden border-t border-border sm:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="bg-muted/40 text-[11px] tracking-[0.04em] text-muted-foreground">
              {COLUMNS.map((column) => (
                <th key={column} scope="col" className="px-5 py-2 font-medium">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading && !list ? (
              [0, 1, 2].map((index) => (
                <tr key={index} aria-hidden="true">
                  <td colSpan={COLUMNS.length} className="px-5 py-2.5">
                    <div className="h-9 animate-pulse rounded-lg bg-muted/60" />
                  </td>
                </tr>
              ))
            ) : error ? (
              <tr>
                <td colSpan={COLUMNS.length}>
                  <div role="alert" className="px-5 py-10 text-center">
                    <span className="mx-auto grid size-10 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                      <AlertTriangle className="size-[18px]" aria-hidden="true" />
                    </span>
                    <p className="mt-3.5 text-sm font-medium">
                      Could not load conversations
                    </p>
                    <p className="mt-1.5 text-[13px] text-muted-foreground">
                      {error}
                    </p>
                    <Button
                      variant="outline"
                      size="sm"
                      className="mt-4"
                      onClick={() => {
                        beginRequest();
                        setReloadKey((key) => key + 1);
                      }}
                    >
                      <RefreshCw className="size-3.5" aria-hidden="true" />
                      Try again
                    </Button>
                  </div>
                </td>
              </tr>
            ) : list && list.items.length > 0 ? (
              list.items.map((conversation) => (
                <tr
                  key={conversation.id}
                  className="border-t border-border transition-colors hover:bg-muted/30"
                >
                  <td className="max-w-44 truncate px-5 py-3 text-[13px]">
                    {customerName(conversation)}
                  </td>
                  <td className="max-w-80 px-5 py-3">
                    <a
                      href={`/dashboard/inbox?conversation=${conversation.id}`}
                      className="block truncate text-[13px] font-medium underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
                    >
                      {conversation.title}
                    </a>
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge tone={STATUS_TONE[conversation.status]}>
                      {STATUS_LABELS[conversation.status]}
                    </StatusBadge>
                  </td>
                  <td className="px-5 py-3 text-[12px] whitespace-nowrap text-muted-foreground">
                    {formatDateTime(conversation.updated_at)}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={COLUMNS.length}>
                  <EmptyState
                    icon={MessagesSquare}
                    title={
                      filtered ? "No matching conversations" : "No conversations yet"
                    }
                    description={
                      filtered
                        ? "Try another search or status filter."
                        : "When customers contact your team, their threads will be listed here. Your company and role control what you can see and do."
                    }
                  />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="border-t border-border sm:hidden">
        {loading && !list ? (
          <div className="space-y-2 p-3" aria-busy="true" aria-label="Loading conversations">
            {[0, 1, 2].map((index) => (
              <div key={index} className="h-20 animate-pulse rounded-xl bg-muted/60" />
            ))}
          </div>
        ) : error ? (
          <div role="alert" className="px-5 py-10 text-center">
            <p className="text-[13px] font-medium">Could not load conversations</p>
            <p className="mt-1 text-xs text-muted-foreground">{error}</p>
            <Button
              variant="outline"
              size="sm"
              className="mt-3"
              onClick={() => {
                beginRequest();
                setReloadKey((key) => key + 1);
              }}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Try again
            </Button>
          </div>
        ) : list && list.items.length > 0 ? (
          <ul className="divide-y divide-border">
            {list.items.map((conversation) => (
              <li key={conversation.id}>
                <a
                  href={`/dashboard/inbox?conversation=${conversation.id}`}
                  className="block px-5 py-3 transition-colors hover:bg-muted/30 focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="truncate text-[13px] font-medium">
                      {conversation.title}
                    </span>
                    <StatusBadge tone={STATUS_TONE[conversation.status]}>
                      {STATUS_LABELS[conversation.status]}
                    </StatusBadge>
                  </span>
                  <span className="mt-1 block truncate text-[11px] text-muted-foreground">
                    {customerName(conversation)} ·{" "}
                    {formatDateTime(conversation.updated_at)}
                  </span>
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={MessagesSquare}
            title={filtered ? "No matching conversations" : "No conversations yet"}
            description={
              filtered
                ? "Try another search or status filter."
                : "Customer threads will be listed here once your team receives them."
            }
          />
        )}
      </div>

      <footer className="flex items-center justify-between gap-2 border-t border-border px-5 py-2.5">
        <span className="text-[11px] tabular-nums text-muted-foreground">
          {total === 0
            ? "0 of 0"
            : `${offset + 1}–${offset + (list?.items.length ?? 0)} of ${total}`}
        </span>
        <div className="flex items-center gap-1">
          <Button
            variant="outline"
            size="sm"
            disabled={!hasPrevious}
            onClick={() => {
              beginRequest();
              setOffset((current) => Math.max(0, current - PAGE_SIZE));
            }}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={!hasNext}
            onClick={() => {
              beginRequest();
              setOffset((current) => current + PAGE_SIZE);
            }}
          >
            Next
          </Button>
        </div>
      </footer>
    </section>
  );
}
