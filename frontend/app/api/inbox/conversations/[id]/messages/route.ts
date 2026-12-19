import { NextResponse } from "next/server";

import { listConversationMessages, sendConversationMessage } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";

import {
  getSessionToken,
  invalidBodyResponse,
  readJsonObject,
  unauthorizedResponse,
} from "../../../_shared";

function numberParam(value: string | null): number | undefined {
  if (value === null || value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

/** List the messages of one conversation, oldest first. */
export async function GET(
  request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const search = new URL(request.url).searchParams;
  const { id } = await context.params;

  try {
    const page = await listConversationMessages(token, id, {
      limit: numberParam(search.get("limit")),
      offset: numberParam(search.get("offset")),
    });
    return NextResponse.json(page);
  } catch (error) {
    return backendErrorResponse(error);
  }
}

/** Send a reply as the signed-in user. The backend owns the sender fields. */
export async function POST(
  request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const body = await readJsonObject(request);
  if (!body || typeof body.content !== "string") return invalidBodyResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(
      await sendConversationMessage(token, id, body.content),
      { status: 201 },
    );
  } catch (error) {
    return backendErrorResponse(error);
  }
}
