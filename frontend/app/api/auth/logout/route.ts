import { NextResponse } from "next/server";

import { logout } from "@/lib/api-client";
import { clearSessionCookie } from "@/lib/session";

import { getSessionToken } from "../../_shared";

/** Revoke the backend tokens and remove the session cookie. */
export async function POST(): Promise<NextResponse> {
  const token = await getSessionToken();
  if (token) {
    try {
      await logout(token);
    } catch {
      // Always clear the local cookie, even when the token is already invalid.
    }
  }
  await clearSessionCookie();
  return new NextResponse(null, { status: 204 });
}
