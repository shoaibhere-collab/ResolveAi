import { NextResponse } from "next/server";

import { listTickets } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import type {
  TicketPriority,
  TicketStatus,
} from "@/types/api";

import { getSessionToken, unauthorizedResponse } from "../_shared";

const STATUSES = new Set<TicketStatus>(["open", "pending", "resolved", "closed"]);
const PRIORITIES = new Set<TicketPriority>(["low", "normal", "high", "urgent"]);

function numberParam(value: string | null): number | undefined {
  if (value === null || value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

/** List the tickets of the signed-in company. */
export async function GET(request: Request): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const search = new URL(request.url).searchParams;
  const status = search.get("status");
  const priority = search.get("priority");

  try {
    const page = await listTickets(token, {
      status:
        status && STATUSES.has(status as TicketStatus)
          ? (status as TicketStatus)
          : undefined,
      priority:
        priority && PRIORITIES.has(priority as TicketPriority)
          ? (priority as TicketPriority)
          : undefined,
      limit: numberParam(search.get("limit")),
      offset: numberParam(search.get("offset")),
    });
    return NextResponse.json(page);
  } catch (error) {
    return backendErrorResponse(error);
  }
}
