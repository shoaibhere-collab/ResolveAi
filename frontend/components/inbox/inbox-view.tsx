"use client";

import {
  AlertTriangle,
  Inbox as InboxIcon,
  Loader2,
  RefreshCw,
  Send,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import {
  canBeAssigned,
  fetchConversation,
  fetchConversations,
  fetchMembers,
  fetchMessages,
  inboxErrorMessage,
  isPermissionError,
  patchConversation,
  sendMessage,
  STATUS_LABELS,
  suggestConversationReply,
} from "@/lib/inbox-client";
import { canManageWorkspace, canWrite, ROLE_LABELS } from "@/lib/permissions";
import { cn, formatDateTime } from "@/lib/utils";
import type {
  ConversationRead,
  ConversationStatus,
  MessageRead,
  Page,
  UserRead,
  UserRole,
} from "@/types/api";

const PAGE_SIZE = 20;
const HISTORY_LIMIT = 100;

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

function memberName(members: Map<string, UserRead>, userId: string | null) {
  if (!userId) return "Unassigned";
  const member = members.get(userId);
  return member ? member.full_name : "Team member";
}

export function InboxView({
  role,
  initialConversationId,
}: {
  role: UserRole;
  initialConversationId?: string;
}) {
  const writer = canWrite(role);
  const manager = canManageWorkspace(role);

  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ConversationStatus | "all">(
    "open",
  );
  const [offset, setOffset] = useState(0);

  const [list, setList] = useState<Page<ConversationRead> | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [listReloadKey, setListReloadKey] = useState(0);

  const [members, setMembers] = useState<UserRead[]>([]);
  const [membersError, setMembersError] = useState(false);

  const [selectedId, setSelectedId] = useState<string | null>(
    initialConversationId ?? null,
  );
  const [detail, setDetail] = useState<ConversationRead | null>(null);
  const [messages, setMessages] = useState<MessageRead[]>([]);
  const [threadLoading, setThreadLoading] = useState(
    initialConversationId !== undefined,
  );
  const [threadError, setThreadError] = useState<string | null>(null);
  const [threadReloadKey, setThreadReloadKey] = useState(0);

  const [reply, setReply] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [aiSuggestion, setAiSuggestion] = useState<{
    suggested_reply: string;
    sources?: Array<{ title?: string | null; score?: number | null }>;
    intent?: string | null;
    confidence?: number | null;
    handoff_recommended?: boolean;
  } | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  const threadEndRef = useRef<HTMLDivElement>(null);
  const detailSectionRef = useRef<HTMLElement>(null);
  const appliedSearch = useRef("");

  const memberById = useMemo(
    () => new Map(members.map((member) => [member.id, member])),
    [members],
  );

  const assignableMembers = useMemo(() => {
    const options = members.filter(canBeAssigned);
    const current = detail?.assigned_to_user_id;
    if (current && !options.some((member) => member.id === current)) {
      const assigned = memberById.get(current);
      if (assigned) return [...options, assigned];
    }
    return options;
  }, [members, detail, memberById]);

  // Debounce typing so each keystroke does not call the API.
  useEffect(() => {
    const timer = setTimeout(() => {
      const next = searchInput.trim();
      if (next === appliedSearch.current) return;
      appliedSearch.current = next;
      setListLoading(true);
      setListError(null);
      setSearch(next);
      setOffset(0);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchInput]);

  // Conversation list.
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
        setListLoading(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setListError(inboxErrorMessage(error));
        setListLoading(false);
      });

    return () => controller.abort();
  }, [search, statusFilter, offset, listReloadKey]);

  // Company members, for customer and assignee names.
  useEffect(() => {
    const controller = new AbortController();

    fetchMembers(controller.signal)
      .then((page) => setMembers(page.items))
      .catch(() => {
        if (!controller.signal.aborted) setMembersError(true);
      });

    return () => controller.abort();
  }, []);

  // Selected conversation and its messages.
  useEffect(() => {
    if (!selectedId) return;

    const controller = new AbortController();

    Promise.all([
      fetchConversation(selectedId, controller.signal),
      fetchMessages(
        selectedId,
        { limit: HISTORY_LIMIT, offset: 0 },
        controller.signal,
      ),
    ])
      .then(([conversation, page]) => {
        setDetail(conversation);
        setMessages(page.items);
        setThreadLoading(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const permission = isPermissionError(error);
        setThreadError(
          permission
            ? "Your role cannot open this conversation."
            : inboxErrorMessage(error),
        );
        setDetail(null);
        setMessages([]);
        setThreadLoading(false);
      });

    return () => controller.abort();
  }, [selectedId, threadReloadKey]);

  useEffect(() => {
    const node = threadEndRef.current;
    if (node && typeof node.scrollIntoView === "function") {
      node.scrollIntoView({ block: "nearest" });
    }
  }, [messages]);

  // On small screens the detail sits below the list. Bring it into view so a
  // tap on a conversation visibly opens it.
  useEffect(() => {
    if (!selectedId || threadLoading) return;
    if (typeof window.matchMedia !== "function") return;
    if (!window.matchMedia("(max-width: 1023px)").matches) return;
    detailSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, [selectedId, threadLoading]);

  function beginListRequest() {
    setListLoading(true);
    setListError(null);
  }

  function selectConversation(conversationId: string) {
    if (conversationId === selectedId) return;
    setSelectedId(conversationId);
    setDetail(null);
    setMessages([]);
    setThreadLoading(true);
    setThreadError(null);
    setActionError(null);
    setReply("");
    setAiSuggestion(null);
    setAiError(null);
    setAiLoading(false);
  }

  function retryThread() {
    setThreadLoading(true);
    setThreadError(null);
    setActionError(null);
    setThreadReloadKey((key) => key + 1);
  }

  function replaceInList(updated: ConversationRead) {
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
  }

  async function handleSend(event: FormEvent) {
    event.preventDefault();
    if (!selectedId || !reply.trim() || busy) return;

    setBusy(true);
    setActionError(null);
    try {
      const created = await sendMessage(selectedId, reply.trim());
      setMessages((current) => [...current, created]);
      setReply("");
      const refreshed = await fetchConversation(selectedId);
      setDetail(refreshed);
      replaceInList(refreshed);
    } catch (error) {
      setActionError(inboxErrorMessage(error, "write"));
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateAiReply() {
    if (!selectedId || aiLoading) return;
    setAiLoading(true);
    setAiError(null);
    try {
      const result = await suggestConversationReply(selectedId);
      setAiSuggestion(result);
      if (result.suggested_reply) setReply(result.suggested_reply);
    } catch (error) {
      setAiError(inboxErrorMessage(error, "read"));
    } finally {
      setAiLoading(false);
    }
  }

  async function handleStatusChange(status: ConversationStatus) {
    if (!selectedId || busy) return;

    setBusy(true);
    setActionError(null);
    try {
      const updated = await patchConversation(selectedId, { status });
      setDetail(updated);
      replaceInList(updated);
      if (statusFilter !== "all" && statusFilter !== status) {
        setList((current) =>
          current
            ? {
                ...current,
                items: current.items.filter((item) => item.id !== updated.id),
                total: Math.max(0, current.total - 1),
              }
            : current,
        );
      }
    } catch (error) {
      setActionError(inboxErrorMessage(error, "write"));
    } finally {
      setBusy(false);
    }
  }

  async function handleAssign(value: string) {
    if (!selectedId || busy) return;

    setBusy(true);
    setActionError(null);
    try {
      const updated = await patchConversation(selectedId, {
        assigned_to_user_id: value || null,
      });
      setDetail(updated);
      replaceInList(updated);
    } catch (error) {
      setActionError(inboxErrorMessage(error, "write"));
    } finally {
      setBusy(false);
    }
  }

  const filtered = search !== "" || statusFilter !== "open";
  const total = list?.total ?? 0;
  const pageStart = total === 0 ? 0 : offset + 1;
  const pageEnd = offset + (list?.items.length ?? 0);
  const hasPrevious = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  return (
    <div className="grid min-h-[520px] overflow-hidden rounded-2xl border border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.03)] lg:grid-cols-[320px_minmax(0,1fr)]">
      <section
        aria-labelledby="inbox-list-heading"
        className="flex min-w-0 flex-col border-b border-border lg:border-r lg:border-b-0"
      >
        <header className="flex h-12 items-center justify-between border-b border-border px-4">
          <h2
            id="inbox-list-heading"
            className="text-[13px] font-semibold tracking-[-0.01em]"
          >
            Conversations
          </h2>
          <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] tabular-nums text-muted-foreground">
            {total}
          </span>
        </header>

        <div className="space-y-2 border-b border-border px-4 py-3">
          <Input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by subject"
            aria-label="Search conversations by subject"
            className="h-9 rounded-lg"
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
                  beginListRequest();
                  setStatusFilter(filter.value);
                  setOffset(0);
                }}
                aria-pressed={statusFilter === filter.value}
                className={cn(
                  "rounded-md px-2 py-1 text-[11px] font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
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

        <div className="min-h-0 flex-1 overflow-y-auto">
          {listLoading && !list ? (
            <div className="space-y-2 p-3" aria-busy="true" aria-label="Loading conversations">
              {[0, 1, 2, 3].map((index) => (
                <div
                  key={index}
                  className="h-16 animate-pulse rounded-xl bg-muted/60"
                />
              ))}
            </div>
          ) : listError ? (
            <div role="alert" className="px-4 py-8 text-center">
              <span className="mx-auto grid size-9 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                <AlertTriangle className="size-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[13px] font-medium">
                Could not load conversations
              </p>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">
                {listError}
              </p>
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => {
                  beginListRequest();
                  setListReloadKey((key) => key + 1);
                }}
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Try again
              </Button>
            </div>
          ) : list && list.items.length > 0 ? (
            <ul className="divide-y divide-border">
              {list.items.map((conversation) => {
                const active = conversation.id === selectedId;
                return (
                  <li key={conversation.id}>
                    <button
                      type="button"
                      onClick={() => selectConversation(conversation.id)}
                      aria-current={active ? "true" : undefined}
                      className={cn(
                        "block w-full px-4 py-3 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:ring-inset",
                        active ? "bg-muted/70" : "hover:bg-muted/40",
                      )}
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
                        {memberName(memberById, conversation.user_id)} ·{" "}
                        {conversation.assigned_to_user_id
                          ? memberName(memberById, conversation.assigned_to_user_id)
                          : "Unassigned"}
                      </span>
                      <span className="mt-0.5 block text-[11px] text-muted-foreground/80">
                        {formatDateTime(conversation.updated_at)}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState
              compact
              icon={InboxIcon}
              title={
                filtered ? "No matching conversations" : "No new messages"
              }
              description={
                filtered
                  ? "Try another search or status filter."
                  : "Messages from your customers will appear here."
              }
            />
          )}
        </div>

        <footer className="flex items-center justify-between gap-2 border-t border-border px-3 py-2">
          <span className="text-[11px] tabular-nums text-muted-foreground">
            {total === 0 ? "0 of 0" : `${pageStart}–${pageEnd} of ${total}`}
          </span>
          <div className="flex items-center gap-1">
            <Button
              variant="outline"
              size="sm"
              disabled={!hasPrevious}
              onClick={() => {
                beginListRequest();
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
                beginListRequest();
                setOffset((current) => current + PAGE_SIZE);
              }}
            >
              Next
            </Button>
          </div>
        </footer>
      </section>

      <section
        ref={detailSectionRef}
        aria-labelledby="inbox-detail-heading"
        className="flex min-h-[420px] min-w-0 scroll-mt-16 flex-col lg:scroll-mt-0"
      >
        {!selectedId ? (
          <div className="grid flex-1 place-items-center px-6 py-10">
            <EmptyState
              icon={InboxIcon}
              title="No conversation selected"
              description="Choose a message from the list to read the thread and reply. Your company and role decide what you can see."
            />
          </div>
        ) : threadLoading ? (
          <div
            className="flex flex-1 items-center justify-center gap-2 text-[13px] text-muted-foreground"
            aria-busy="true"
          >
            <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            Loading conversation…
          </div>
        ) : threadError ? (
          <div role="alert" className="grid flex-1 place-items-center px-6 py-10">
            <div className="text-center">
              <span className="mx-auto grid size-10 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                <AlertTriangle className="size-[18px]" aria-hidden="true" />
              </span>
              <p className="mt-3.5 text-sm font-medium">
                Conversation unavailable
              </p>
              <p className="mt-1.5 max-w-sm text-[13px] leading-5 text-muted-foreground">
                {threadError}
              </p>
              <Button
                variant="outline"
                size="sm"
                className="mt-4"
                onClick={retryThread}
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Try again
              </Button>
            </div>
          </div>
        ) : detail ? (
          <>
            <header className="border-b border-border px-5 py-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2
                    id="inbox-detail-heading"
                    className="truncate text-[15px] font-semibold tracking-[-0.01em]"
                  >
                    {detail.title}
                  </h2>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    Customer: {memberName(memberById, detail.user_id)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <label htmlFor="conversation-status" className="sr-only">
                    Conversation status
                  </label>
                  <select
                    id="conversation-status"
                    value={detail.status}
                    disabled={!writer || busy}
                    onChange={(event) =>
                      void handleStatusChange(
                        event.target.value as ConversationStatus,
                      )
                    }
                    className="h-8 rounded-lg border border-border bg-card px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/30 disabled:opacity-60"
                  >
                    {(
                      ["open", "pending", "closed"] as ConversationStatus[]
                    ).map((status) => (
                      <option key={status} value={status}>
                        {STATUS_LABELS[status]}
                      </option>
                    ))}
                  </select>

                  {manager && (
                    <>
                      <label htmlFor="conversation-assignee" className="sr-only">
                        Assigned agent
                      </label>
                      <select
                        id="conversation-assignee"
                        value={detail.assigned_to_user_id ?? ""}
                        disabled={busy}
                        onChange={(event) => void handleAssign(event.target.value)}
                        className="h-8 max-w-44 rounded-lg border border-border bg-card px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/30 disabled:opacity-60"
                      >
                        <option value="">Unassigned</option>
                        {assignableMembers.map((member) => (
                          <option key={member.id} value={member.id}>
                            {member.full_name}
                          </option>
                        ))}
                      </select>
                    </>
                  )}
                </div>
              </div>
            </header>

            {actionError && (
              <div
                role="alert"
                className="border-b border-border bg-destructive/5 px-5 py-2 text-xs text-destructive"
              >
                {actionError}
              </div>
            )}

            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-5 py-4">
              {messages.length === 0 ? (
                <p className="py-8 text-center text-xs text-muted-foreground">
                  No messages in this conversation yet.
                </p>
              ) : (
                messages.map((message) => {
                  const fromAgent = message.sender_type === "agent";
                  const fromSystem = message.sender_type === "system";
                  return (
                    <div
                      key={message.id}
                      className={cn(
                        "max-w-[85%] rounded-2xl px-3.5 py-2.5",
                        fromAgent
                          ? "ml-auto bg-primary text-primary-foreground"
                          : "bg-muted text-foreground",
                        fromSystem && "mx-auto text-center text-xs",
                      )}
                    >
                      <p
                        className={cn(
                          "text-[10px] font-medium tracking-[0.04em] uppercase",
                          fromAgent
                            ? "text-primary-foreground/60"
                            : "text-muted-foreground",
                        )}
                      >
                        {fromAgent
                          ? memberName(memberById, message.sender_user_id)
                          : fromSystem
                            ? "System"
                            : (message.sender_user_id
                                ? (memberById.get(message.sender_user_id)
                                    ?.full_name ?? "Customer")
                                : "Customer")}
                        {" · "}
                        {formatDateTime(message.created_at)}
                      </p>
                      <p className="mt-1 text-[13px] leading-5 whitespace-pre-wrap">
                        {message.content}
                      </p>
                    </div>
                  );
                })
              )}
              <div ref={threadEndRef} />
            </div>

            <div className="border-t border-border px-5 py-3">
              {writer && (
                <div className="mb-3 space-y-2">
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void handleGenerateAiReply()}
                      disabled={aiLoading || !selectedId}
                    >
                      {aiLoading ? (
                        <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                      ) : null}
                      Generate AI reply
                    </Button>
                    {aiError && (
                      <span className="text-xs text-destructive">{aiError}</span>
                    )}
                  </div>
                  {aiSuggestion && (
                    <div className="rounded-xl border border-border bg-muted/30 px-3 py-2 text-xs">
                      <p className="font-medium text-foreground">
                        AI suggestion
                        {aiSuggestion.intent ? ` · ${aiSuggestion.intent}` : ""}
                        {typeof aiSuggestion.confidence === "number"
                          ? ` · ${Math.round(aiSuggestion.confidence * 100)}%`
                          : ""}
                        {aiSuggestion.handoff_recommended ? " · Handoff recommended" : ""}
                      </p>
                      {aiSuggestion.sources && aiSuggestion.sources.length > 0 && (
                        <p className="mt-1 text-muted-foreground">
                          Sources:{" "}
                          {aiSuggestion.sources
                            .map((source) => source.title)
                            .filter(Boolean)
                            .join(", ")}
                        </p>
                      )}
                      <p className="mt-1 text-muted-foreground">
                        Edit the reply below before sending.
                      </p>
                    </div>
                  )}
                </div>
              )}
              {writer ? (
                <form onSubmit={handleSend} className="flex items-end gap-2">
                  <label htmlFor="conversation-reply" className="sr-only">
                    Reply to the customer
                  </label>
                  <textarea
                    id="conversation-reply"
                    value={reply}
                    onChange={(event) => setReply(event.target.value)}
                    rows={2}
                    placeholder="Write a reply…"
                    className="min-h-[52px] flex-1 resize-none rounded-xl border border-input bg-card px-3 py-2 text-[13px] shadow-[inset_0_1px_2px_rgba(16,16,20,0.03)] outline-none placeholder:text-muted-foreground/60 focus-visible:border-foreground/40 focus-visible:ring-2 focus-visible:ring-ring/15"
                  />
                  <Button
                    type="submit"
                    disabled={busy || !reply.trim()}
                    className="h-[52px] px-4"
                  >
                    {busy ? (
                      <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Send className="size-4" aria-hidden="true" />
                    )}
                    Send
                  </Button>
                </form>
              ) : (
                <p className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Badge variant="muted">Read only</Badge>
                  {ROLE_LABELS[role]} access cannot send replies or change this
                  conversation.
                </p>
              )}
              {membersError && (
                <p className="mt-2 text-[11px] text-muted-foreground">
                  Team names are unavailable right now.
                </p>
              )}
            </div>
          </>
        ) : null}
      </section>
    </div>
  );
}
