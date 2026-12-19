import { NextResponse } from "next/server";

import { updateTicket } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import type {
  TicketPriority,
  TicketStatus,
  TicketUpdateRequest,
} from "@/types/api";

import {
  getSessionToken,
  invalidBodyResponse,
  readJsonObject,
  unauthorizedResponse,
} from "../../_shared";

const STATUSES = new Set<TicketStatus>(["open", "pending", "resolved", "closed"]);
const PRIORITIES = new Set<TicketPriority>(["low", "normal", "high", "urgent"]);

/** Apply an explicit, approved change to one ticket. */
export async function PATCH(
  request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const body = await readJsonObject(request);
  if (!body) return invalidBodyResponse();

  const payload: TicketUpdateRequest = {};

  const expectedPriorityAliases = [
    "expected_priority",
    "base_priority",
    "current_priority",
    "ticket_priority",
    "classified_priority",
    "from_priority",
    "source_priority",
    "original_priority",
  ];
  for (const alias of expectedPriorityAliases) {
    const value = body[alias];
    if (typeof value === "string" && PRIORITIES.has(value as TicketPriority)) {
      (payload as Record<string, unknown>)[alias] = value;
    }
  }

  if (
    typeof body.status === "string" &&
    STATUSES.has(body.status as TicketStatus)
  ) {
    payload.status = body.status as TicketStatus;
  }
  if (
    typeof body.priority === "string" &&
    PRIORITIES.has(body.priority as TicketPriority)
  ) {
    payload.priority = body.priority as TicketPriority;
  }
  if (typeof body.subject === "string") payload.subject = body.subject;
  if (typeof body.description === "string") {
    payload.description = body.description;
  }
  if (
    body.assigned_to_user_id === null ||
    typeof body.assigned_to_user_id === "string"
  ) {
    payload.assigned_to_user_id = body.assigned_to_user_id;
  }

  if (Object.keys(payload).length === 0) {
    return NextResponse.json(
      { detail: "Send a priority, status or other field to update." },
      { status: 400 },
    );
  }

  const { id } = await context.params;

  try {
    return NextResponse.json(await updateTicket(token, id, payload));
  } catch (error) {
    return backendErrorResponse(error);
  }
}
