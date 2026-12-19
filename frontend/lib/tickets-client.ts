/**
 * Browser-side access to the tickets API.
 *
 * The backend token stays in an httpOnly cookie. The browser calls same-origin
 * route handlers under `/api/tickets/*`, which attach the token.
 */

import type {
  Page,
  TicketClassification,
  TicketListParams,
  TicketPriority,
  TicketRead,
  TicketStatus,
  TicketUpdateRequest,
} from "@/types/api";

/** Error from a tickets route handler. */
export class TicketsApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "TicketsApiError";
    this.status = status;
  }
}

async function ticketsRequest<T>(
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
    throw new TicketsApiError(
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
    throw new TicketsApiError(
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

/** List tickets with filters and pagination. */
export function fetchTickets(
  params: TicketListParams = {},
  signal?: AbortSignal,
): Promise<Page<TicketRead>> {
  const query = buildQuery({
    status: params.status,
    priority: params.priority,
    limit: params.limit,
    offset: params.offset,
  });
  return ticketsRequest<Page<TicketRead>>(`/api/tickets${query}`, {
    cache: "no-store",
    signal,
  });
}

/** Ask for a classification suggestion. This never changes the ticket. */
export function classifyTicket(
  ticketId: string,
  signal?: AbortSignal,
): Promise<TicketClassification> {
  return ticketsRequest<TicketClassification>(
    `/api/tickets/${encodeURIComponent(ticketId)}/classify`,
    { method: "POST", cache: "no-store", signal },
  );
}

/** Apply an approved change to one ticket. */
export function patchTicket(
  ticketId: string,
  payload: TicketUpdateRequest,
): Promise<TicketRead> {
  return ticketsRequest<TicketRead>(
    `/api/tickets/${encodeURIComponent(ticketId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

/** Turn a tickets failure into short, useful text for the panel. */
export function ticketsErrorMessage(
  error: unknown,
  action: "read" | "write" = "read",
): string {
  if (error instanceof TicketsApiError) {
    if (error.status === 401) return "Your session has expired. Sign in again.";
    if (error.status === 403) {
      return action === "write"
        ? "Your role cannot change tickets."
        : "Your role cannot view these tickets.";
    }
    if (error.status === 404) return "This ticket is no longer available.";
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

export const TICKET_STATUS_LABELS: Record<TicketStatus, string> = {
  open: "Open",
  pending: "Pending",
  resolved: "Resolved",
  closed: "Closed",
};

export const TICKET_PRIORITY_LABELS: Record<TicketPriority, string> = {
  low: "Low",
  normal: "Normal",
  high: "High",
  urgent: "Urgent",
};

export const TICKET_STATUS_TONE: Record<
  TicketStatus,
  "success" | "warning" | "neutral" | "info"
> = {
  open: "success",
  pending: "warning",
  resolved: "info",
  closed: "neutral",
};

export const TICKET_PRIORITY_TONE: Record<
  TicketPriority,
  "success" | "warning" | "neutral" | "danger"
> = {
  low: "neutral",
  normal: "success",
  high: "warning",
  urgent: "danger",
};

/** True when the result asks a person to review it before changes apply. */
export function needsReview(classification: TicketClassification): boolean {
  return (
    classification.needs_human_review ||
    classification.requires_human_review ||
    classification.human_review_required
  );
}

/** True when approving the suggestion would change the ticket priority. */
export function changesPriority(
  ticket: TicketRead,
  classification: TicketClassification,
): boolean {
  return ticket.priority !== (classification.suggested_priority ?? classification.priority);
}

/** Show a category value as a readable label. */
export function categoryLabel(category: string): string {
  return category
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
