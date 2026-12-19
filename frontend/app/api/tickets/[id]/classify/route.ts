import { NextResponse } from "next/server";

import { classifyTicket } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";

import { getSessionToken, unauthorizedResponse } from "../../../_shared";

/** Suggest a classification without changing the ticket. */
export async function POST(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(await classifyTicket(token, id));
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
    return NextResponse.json(await classifyTicket(token, id));
  } catch (error) {
    return backendErrorResponse(error);
  }
}
