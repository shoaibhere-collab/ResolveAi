/**
 * Browser-side access to the Inbox API.
 *
 * The backend token lives in an httpOnly cookie, so the browser calls the
 * same-origin route handlers under `/api/inbox/*`. Those handlers attach the
 * token and forward the request to the backend.
 */

import type {
  ConversationAiReply,
  ConversationListParams,
  ConversationRead,
  ConversationStatus,
  ConversationUpdateRequest,
  MessageRead,
  Page,
  UserRead,
} from "@/types/api";

/** Error from an Inbox route handler. */
export class InboxApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "InboxApiError";
    this.status = status;
  }
}

async function inboxRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(path, {
      ...init,
      headers: { Accept: "application/json", ...init.headers },
      credentials: "same-origin",
    });
  } catch {
    throw new InboxApiError(
      "Could not reach the server. Check your connection and try again.",
      0,
    );
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    body = undefined;
  }

  if (!response.ok) {
    const detail = (body as { detail?: unknown } | undefined)?.detail;
    throw new InboxApiError(
      typeof detail === "string" && detail.trim()
        ? detail
        : "Something went wrong. Please try again.",
      response.status,
    );
  }

  return body as T;
}

function buildQuery(
  params: Record<string, string | number | undefined>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

/** List conversations with filters and pagination. */
export function fetchConversations(
  params: ConversationListParams = {},
  signal?: AbortSignal,
): Promise<Page<ConversationRead>> {
  const query = buildQuery({
    status: params.status,
    search: params.search?.trim() || undefined,
    limit: params.limit,
    offset: params.offset,
  });
  return inboxRequest<Page<ConversationRead>>(
    `/api/inbox/conversations${query}`,
    { cache: "no-store", signal },
  );
}

/** Load one conversation. */
export function fetchConversation(
  conversationId: string,
  signal?: AbortSignal,
): Promise<ConversationRead> {
  return inboxRequest<ConversationRead>(
    `/api/inbox/conversations/${encodeURIComponent(conversationId)}`,
    { cache: "no-store", signal },
  );
}

/** Load the message history of one conversation. */
export function fetchMessages(
  conversationId: string,
  params: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<Page<MessageRead>> {
  const query = buildQuery({ limit: params.limit, offset: params.offset });
  return inboxRequest<Page<MessageRead>>(
    `/api/inbox/conversations/${encodeURIComponent(conversationId)}/messages${query}`,
    { cache: "no-store", signal },
  );
}

/** Send a reply in a conversation. */
export function suggestConversationReply(
  conversationId: string,
): Promise<ConversationAiReply> {
  return inboxRequest<ConversationAiReply>(
    `/api/inbox/conversations/${encodeURIComponent(conversationId)}/ai-reply`,
    { method: "POST", cache: "no-store" },
  );
}

export function sendMessage(
  conversationId: string,
  content: string,
): Promise<MessageRead> {
  return inboxRequest<MessageRead>(
    `/api/inbox/conversations/${encodeURIComponent(conversationId)}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    },
  );
}

/** Change a conversation's status, title or assignee. */
export function patchConversation(
  conversationId: string,
  payload: ConversationUpdateRequest,
): Promise<ConversationRead> {
  return inboxRequest<ConversationRead>(
    `/api/inbox/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

/** Load the members of the company for names and assignment choices. */
export function fetchMembers(signal?: AbortSignal): Promise<Page<UserRead>> {
  return inboxRequest<Page<UserRead>>("/api/inbox/users", {
    cache: "no-store",
    signal,
  });
}

/** Turn an Inbox failure into short, useful text for the panel. */
export function inboxErrorMessage(
  error: unknown,
  action: "read" | "write" = "read",
): string {
  if (error instanceof InboxApiError) {
    if (error.status === 401) return "Your session has expired. Sign in again.";
    if (error.status === 403) {
      return action === "write"
        ? "Your role cannot change this conversation."
        : "Your role cannot view this conversation.";
    }
    if (error.status === 404) {
      return "This conversation is no longer available.";
    }
    if (error.status === 0) {
      return "Could not reach the server. Check your connection and try again.";
    }
    if (error.status >= 500) {
      return "The server is unavailable. Try again shortly.";
    }
    return error.message;
  }

  return "Something went wrong. Please try again.";
}

/** True when the failure means the caller may not act on conversations. */
export function isPermissionError(error: unknown): boolean {
  return error instanceof InboxApiError && error.status === 403;
}

/** Only active agents, admins and owners can be assigned to a conversation. */
export function canBeAssigned(member: UserRead): boolean {
  return (
    member.is_active &&
    (member.role === "owner" || member.role === "admin" || member.role === "agent")
  );
}

/** A short label for a conversation status. */
export const STATUS_LABELS: Record<ConversationStatus, string> = {
  open: "Open",
  pending: "Pending",
  closed: "Closed",
};
