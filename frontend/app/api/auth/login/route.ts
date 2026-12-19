import { NextResponse } from "next/server";

import { login } from "@/lib/api-client";
import { setSessionCookie } from "@/lib/session";
import type { LoginRequest } from "@/types/api";

import { authErrorResponse } from "../_shared";

/** Validate credentials with the backend and store the token in a cookie. */
export async function POST(request: Request): Promise<NextResponse> {
  let body: Partial<LoginRequest>;

  try {
    body = (await request.json()) as Partial<LoginRequest>;
  } catch {
    return NextResponse.json(
      { detail: "Send a valid JSON request body." },
      { status: 400 },
    );
  }

  if (
    typeof body.company_slug !== "string" ||
    typeof body.email !== "string" ||
    typeof body.password !== "string"
  ) {
    return NextResponse.json(
      { detail: "Workspace, email and password are required." },
      { status: 400 },
    );
  }

  try {
    const result = await login({
      company_slug: body.company_slug.trim(),
      email: body.email.trim(),
      password: body.password,
    });
    await setSessionCookie(result.access_token, result.expires_in);

    return NextResponse.json({
      user: result.user,
      company: result.company,
      must_change_password: Boolean(result.must_change_password),
    });
  } catch (error) {
    return authErrorResponse(error);
  }
}
