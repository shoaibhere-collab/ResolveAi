import { NextResponse } from "next/server";

import {
  deleteKnowledgeDocument,
  getKnowledgeDocument,
} from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";

import { getSessionToken, unauthorizedResponse } from "../../../_shared";

/** Read one knowledge document of the signed-in company. */
export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    return NextResponse.json(await getKnowledgeDocument(token, id));
  } catch (error) {
    return backendErrorResponse(error);
  }
}

/** Delete one knowledge document, its chunks and its stored file. */
export async function DELETE(
  _request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const { id } = await context.params;

  try {
    await deleteKnowledgeDocument(token, id);
    return new NextResponse(null, { status: 204 });
  } catch (error) {
    return backendErrorResponse(error);
  }
}
