import "server-only";

import { cache } from "react";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { ApiError, getMe } from "@/lib/api-client";
import { SESSION_COOKIE } from "@/lib/session-config";
import type { MeResponse } from "@/types/api";

export type SessionState =
  | { status: "authenticated"; session: MeResponse }
  | { status: "anonymous" }
  | { status: "unavailable" };

/** Set the httpOnly session cookie after a successful backend login. */
export async function setSessionCookie(
  token: string,
  expiresInSeconds: number,
): Promise<void> {
  const store = await cookies();
  store.set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: Math.max(60, expiresInSeconds),
  });
}

/** Delete the session cookie. Only call this from a route handler or action. */
export async function clearSessionCookie(): Promise<void> {
  const store = await cookies();
  store.delete(SESSION_COOKIE);
}

/**
 * Read the cookie and verify it with the backend.
 *
 * A missing or rejected token means anonymous. Network and server failures are
 * reported separately so the UI can show an outage instead of a login prompt.
 */
export const getSessionState = cache(async (): Promise<SessionState> => {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return { status: "anonymous" };

  try {
    const session = await getMe(token);
    return { status: "authenticated", session };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return { status: "anonymous" };
    }
    return { status: "unavailable" };
  }
});

/** Read the raw session token for server-side API calls. */
export async function getSessionToken(): Promise<string | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  return token && token.trim() ? token : null;
}

/** Return the session or redirect to login. */
export async function requireSession(): Promise<MeResponse> {
  const state = await getSessionState();
  if (state.status === "authenticated") return state.session;
  if (state.status === "anonymous") redirect("/login");
  throw new Error("The ResolveAI API is unavailable.");
}
