import { NextResponse } from "next/server";

import { updatePassword } from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import { clearSessionCookie } from "@/lib/session";

import { getSessionToken, unauthorizedResponse } from "../../_shared";

/** Change the signed-in user's password. */
export async function POST(request: Request): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  let body: { new_password?: unknown; password?: unknown };
  try {
    body = (await request.json()) as typeof body;
  } catch {
    return NextResponse.json(
      { detail: "Send a valid JSON request body." },
      { status: 400 },
    );
  }

  const value =
    typeof body.new_password === "string"
      ? body.new_password
      : typeof body.password === "string"
        ? body.password
        : null;

  if (value === null) {
    return NextResponse.json(
      { detail: "Enter a new password." },
      { status: 400 },
    );
  }
  if (value.length < 8 || value.length > 128) {
    return NextResponse.json(
      { detail: "Use 8 to 128 characters." },
      { status: 422 },
    );
  }

  try {
    const result = await updatePassword(token, value);
    // The backend revoked every token for this user during the password change.
    await clearSessionCookie();
    return NextResponse.json({
      user: result.user,
      company: result.company,
      must_change_password: false,
    });
  } catch (error) {
    return backendErrorResponse(error);
  }
}
