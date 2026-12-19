"use client";

import {
  AlertTriangle,
  Check,
  Loader2,
  RefreshCw,
  Sparkles,
  Ticket,
} from "lucide-react";
import { useEffect, useState } from "react";

import { DetailRow } from "@/components/dashboard/detail-row";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { canWrite } from "@/lib/permissions";
import {
  categoryLabel,
  changesPriority,
  classifyTicket,
  fetchTickets,
  needsReview,
  patchTicket,
  TICKET_PRIORITY_LABELS,
  TICKET_PRIORITY_TONE,
  TICKET_STATUS_LABELS,
  TICKET_STATUS_TONE,
  ticketsErrorMessage,
} from "@/lib/tickets-client";
import { formatDateTime } from "@/lib/utils";
import type {
  Page,
  TicketClassification,
  TicketRead,
  UserRole,
} from "@/types/api";

const PAGE_SIZE = 20;

export function TicketsView({ role }: { role: UserRole }) {
  const writer = canWrite(role);

  const [offset, setOffset] = useState(0);
  const [list, setList] = useState<Page<TicketRead> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [classifyingId, setClassifyingId] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, TicketClassification>>(
    {},
  );
  const [classifyError, setClassifyError] = useState<string | null>(null);

  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    fetchTickets({ limit: PAGE_SIZE, offset }, controller.signal)
      .then((page) => {
        setList(page);
        setLoading(false);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(ticketsErrorMessage(cause));
        setLoading(false);
      });

    return () => controller.abort();
  }, [offset, reloadKey]);

  async function handleClassify(ticket: TicketRead) {
    if (classifyingId) return;
    setSelectedId(ticket.id);
    setClassifyingId(ticket.id);
    setClassifyError(null);
    setActionError(null);
    setNotice(null);

    try {
      const result = await classifyTicket(ticket.id);
      setResults((current) => ({ ...current, [ticket.id]: result }));
    } catch (cause) {
      setClassifyError(ticketsErrorMessage(cause));
    } finally {
      setClassifyingId(null);
    }
  }

  async function handleApprove(
    ticket: TicketRead,
    result: TicketClassification,
  ) {
    if (!writer || approvingId) return;

    setApprovingId(ticket.id);
    setActionError(null);
    setNotice(null);

    try {
      const basePriority =
        result.ticket_priority ??
        result.base_priority ??
        result.current_priority ??
        ticket.priority;
      const updated = await patchTicket(ticket.id, {
        priority: result.suggested_priority ?? result.priority,
        expected_priority: basePriority,
        base_priority: basePriority,
        current_priority: basePriority,
        ticket_priority: basePriority,
        classified_priority: basePriority,
      });
      setList((current) =>
        current
          ? {
              ...current,
              items: current.items.map((item) =>
                item.id === updated.id ? updated : item,
              ),
            }
          : current,
      );
      setNotice(
        `Approved changes for "${updated.subject}". Priority is now ${
          TICKET_PRIORITY_LABELS[updated.priority]
        }.`,
      );
    } catch (cause) {
      setActionError(ticketsErrorMessage(cause, "write"));
    } finally {
      setApprovingId(null);
    }
  }

  const total = list?.total ?? 0;
  const hasPrevious = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  return (
    <section
      aria-labelledby="tickets-heading"
      className="overflow-hidden rounded-2xl border border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.03)]"
    >
      <header className="flex min-h-14 flex-wrap items-center justify-between gap-3 px-5 py-3">
        <div className="flex items-center gap-2.5">
          <h2
            id="tickets-heading"
            className="text-[13px] font-semibold tracking-[-0.01em]"
          >
            All tickets
          </h2>
          <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] tabular-nums text-muted-foreground">
            {total} total
          </span>
        </div>
        {!writer && <Badge variant="muted">Read only</Badge>}
      </header>

      {notice && (
        <div
          role="status"
          className="border-t border-border bg-success/5 px-5 py-2 text-xs text-success"
        >
          {notice}
        </div>
      )}
      {actionError && (
        <div
          role="alert"
          className="border-t border-border bg-destructive/5 px-5 py-2 text-xs text-destructive"
        >
          {actionError}
        </div>
      )}

      {loading && !list ? (
        <div
          className="space-y-2 border-t border-border p-3"
          aria-busy="true"
          aria-label="Loading tickets"
        >
          {[0, 1, 2].map((index) => (
            <div
              key={index}
              className="h-20 animate-pulse rounded-xl bg-muted/60"
            />
          ))}
        </div>
      ) : error ? (
        <div role="alert" className="border-t border-border px-5 py-10 text-center">
          <span className="mx-auto grid size-10 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
            <AlertTriangle className="size-[18px]" aria-hidden="true" />
          </span>
          <p className="mt-3.5 text-sm font-medium">Could not load tickets</p>
          <p className="mt-1.5 text-[13px] text-muted-foreground">{error}</p>
          <Button
            variant="outline"
            size="sm"
            className="mt-4"
            onClick={() => {
              setLoading(true);
              setError(null);
              setReloadKey((key) => key + 1);
            }}
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            Try again
          </Button>
        </div>
      ) : list && list.items.length > 0 ? (
        <ul className="divide-y divide-border border-t border-border">
          {list.items.map((ticket) => {
            const result = results[ticket.id];
            const selected = selectedId === ticket.id;
            const busy = classifyingId === ticket.id;
            const review = result ? needsReview(result) : false;

            return (
              <li key={ticket.id} className={selected ? "bg-muted/20" : undefined}>
                <div className="flex flex-wrap items-start justify-between gap-3 px-5 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[13px] font-medium">
                      {ticket.subject}
                    </p>
                    <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                      {ticket.description}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-3">
                      <StatusBadge tone={TICKET_STATUS_TONE[ticket.status]}>
                        {TICKET_STATUS_LABELS[ticket.status]}
                      </StatusBadge>
                      <StatusBadge tone={TICKET_PRIORITY_TONE[ticket.priority]}>
                        {TICKET_PRIORITY_LABELS[ticket.priority]}
                      </StatusBadge>
                      <span className="text-[11px] text-muted-foreground">
                        Updated {formatDateTime(ticket.updated_at)}
                      </span>
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant={selected && result ? "outline" : "default"}
                    onClick={() => void handleClassify(ticket)}
                    disabled={classifyingId !== null}
                    aria-label={`Classify ${ticket.subject} with AI`}
                  >
                    {busy ? (
                      <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Sparkles className="size-3.5" aria-hidden="true" />
                    )}
                    {busy ? "Classifying…" : "Classify with AI"}
                  </Button>
                </div>

                {selected && busy && (
                  <div
                    className="flex items-center gap-2 border-t border-border px-5 py-4 text-[13px] text-muted-foreground"
                    aria-busy="true"
                  >
                    <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    Classifying ticket…
                  </div>
                )}

                {selected && !busy && classifyError && (
                  <div
                    role="alert"
                    className="border-t border-border px-5 py-4 text-center"
                  >
                    <p className="text-[13px] font-medium">
                      Could not classify this ticket
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {classifyError}
                    </p>
                    <Button
                      variant="outline"
                      size="sm"
                      className="mt-3"
                      onClick={() => void handleClassify(ticket)}
                    >
                      <RefreshCw className="size-3.5" aria-hidden="true" />
                      Try again
                    </Button>
                  </div>
                )}

                {result && (
                  <div className="border-t border-border bg-muted/10 px-5 py-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-[13px] font-semibold">
                          AI classification suggestion
                        </h3>
                        <Badge variant={review ? "destructive" : "default"}>
                          {review
                            ? "Needs human review"
                            : "Ready for approval"}
                        </Badge>
                        <Badge variant="muted">No changes saved yet</Badge>
                      </div>
                      {writer ? (
                        changesPriority(ticket, result) ? (
                          <Button
                            size="sm"
                            onClick={() => void handleApprove(ticket, result)}
                            disabled={approvingId !== null}
                          >
                            {approvingId === ticket.id ? (
                              <Loader2
                                className="size-3.5 animate-spin"
                                aria-hidden="true"
                              />
                            ) : (
                              <Check className="size-3.5" aria-hidden="true" />
                            )}
                            Approve changes
                          </Button>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">
                            No priority change needed
                          </span>
                        )
                      ) : (
                        <Badge variant="muted">Read only</Badge>
                      )}
                    </div>

                    <dl className="mt-2 divide-y divide-border">
                      <DetailRow label="Category">
                        {categoryLabel(result.category)}
                      </DetailRow>
                      <DetailRow label="Suggested priority">
                        {TICKET_PRIORITY_LABELS[
                          result.suggested_priority ?? result.priority
                        ]}
                      </DetailRow>
                      <DetailRow label="Intent">{result.intent}</DetailRow>
                      <DetailRow label="Confidence">
                        {Math.round(result.confidence * 100)}%
                      </DetailRow>
                      <DetailRow label="Language">
                        {result.language} ({result.language_variant})
                      </DetailRow>
                      <DetailRow label="Human review">
                        {review ? "Required" : "Not required"}
                      </DetailRow>
                      <DetailRow label="Reasoning">
                        {result.reasoning}
                      </DetailRow>
                      <DetailRow label="Assigned user">
                        {result.assigned_to_user_id ?? "Unassigned"}
                      </DetailRow>
                    </dl>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="border-t border-border">
          <EmptyState
            icon={Ticket}
            title="No tickets yet"
            description="When your team creates support tickets, they will be listed here for AI classification."
          />
        </div>
      )}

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
            disabled={!hasPrevious || loading}
            onClick={() => {
              setLoading(true);
              setError(null);
              setOffset((current) => Math.max(0, current - PAGE_SIZE));
            }}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={!hasNext || loading}
            onClick={() => {
              setLoading(true);
              setError(null);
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
