import { NextResponse } from "next/server";

import { listUsers } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";

import { getSessionToken, unauthorizedResponse } from "../_shared";

/** List members of the signed-in company for names and agent assignment. */
export async function GET(): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  try {
    return NextResponse.json(await listUsers(token));
  } catch (error) {
    return backendErrorResponse(error);
  }
}
