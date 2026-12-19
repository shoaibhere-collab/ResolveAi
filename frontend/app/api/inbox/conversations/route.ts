import { NextResponse } from "next/server";

import { listConversations } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import type { ConversationStatus } from "@/types/api";

import { getSessionToken, unauthorizedResponse } from "../_shared";

const STATUSES = new Set<ConversationStatus>(["open", "pending", "closed"]);

function numberParam(value: string | null): number | undefined {
  if (value === null || value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

/** List the conversations of the signed-in company. */
export async function GET(request: Request): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const search = new URL(request.url).searchParams;
  const status = search.get("status");
  const searchTerm = search.get("search")?.trim() ?? "";

  try {
    const page = await listConversations(token, {
      status:
        status && STATUSES.has(status as ConversationStatus)
          ? (status as ConversationStatus)
          : undefined,
      search: searchTerm || undefined,
      assigned_to_user_id: search.get("assigned_to_user_id") ?? undefined,
      limit: numberParam(search.get("limit")),
      offset: numberParam(search.get("offset")),
    });
    return NextResponse.json(page);
  } catch (error) {
    return backendErrorResponse(error);
  }
}
