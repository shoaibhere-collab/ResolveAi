import { NextResponse } from "next/server";

import { suggestConversationReply } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";

import {
  getSessionToken,
  unauthorizedResponse,
} from "../../../_shared";

export async function POST(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(await suggestConversationReply(token, id));
  } catch (error) {
    return backendErrorResponse(error);
  }
}

export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(await suggestConversationReply(token, id));
  } catch (error) {
    return backendErrorResponse(error);
  }
}
