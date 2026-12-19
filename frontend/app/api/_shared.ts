import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { SESSION_COOKIE } from "@/lib/session-config";

/** Read the httpOnly session cookie. Browser scripts never see this token. */
export async function getSessionToken(): Promise<string | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  return token && token.trim() ? token : null;
}

export function unauthorizedResponse(): NextResponse {
  return NextResponse.json(
    { detail: "Your session has expired. Sign in again." },
    { status: 401 },
  );
}

export function invalidBodyResponse(): NextResponse {
  return NextResponse.json(
    { detail: "Send a valid JSON request body." },
    { status: 400 },
  );
}

/** Read a JSON object body, or return null when the body is not an object. */
export async function readJsonObject(
  request: Request,
): Promise<Record<string, unknown> | null> {
  try {
    const body = (await request.json()) as unknown;
    if (typeof body !== "object" || body === null || Array.isArray(body)) {
      return null;
    }
    return body as Record<string, unknown>;
  } catch {
    return null;
  }
}
