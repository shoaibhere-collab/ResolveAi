import { NextResponse } from "next/server";

import { getConversation, updateConversation } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import type { ConversationStatus } from "@/types/api";

import {
  getSessionToken,
  invalidBodyResponse,
  readJsonObject,
  unauthorizedResponse,
} from "../../_shared";

const STATUSES = new Set<ConversationStatus>(["open", "pending", "closed"]);

/** Read one conversation of the signed-in company. */
export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(await getConversation(token, id));
  } catch (error) {
    return backendErrorResponse(error);
  }
}

/** Change the status, title or assignee of one conversation. */
export async function PATCH(
  request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const body = await readJsonObject(request);
  if (!body) return invalidBodyResponse();

  const payload: {
    status?: ConversationStatus;
    title?: string;
    assigned_to_user_id?: string | null;
  } = {};

  if (typeof body.status === "string" && STATUSES.has(body.status as ConversationStatus)) {
    payload.status = body.status as ConversationStatus;
  }
  if (typeof body.title === "string") payload.title = body.title;
  if (
    body.assigned_to_user_id === null ||
    typeof body.assigned_to_user_id === "string"
  ) {
    payload.assigned_to_user_id = body.assigned_to_user_id;
  }

  if (Object.keys(payload).length === 0) {
    return NextResponse.json(
      { detail: "Send a status, title or assignee to update." },
      { status: 400 },
    );
  }

  const { id } = await context.params;

  try {
    return NextResponse.json(await updateConversation(token, id, payload));
  } catch (error) {
    return backendErrorResponse(error);
  }
}
