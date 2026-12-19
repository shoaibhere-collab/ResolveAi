import { NextResponse } from "next/server";

import { signup } from "@/lib/api-client";
import { setSessionCookie } from "@/lib/session";
import type { SignupRequest } from "@/types/api";

import { authErrorResponse } from "../_shared";

/** Register a company and its owner, then store the token in a cookie. */
export async function POST(request: Request): Promise<NextResponse> {
  let body: Partial<SignupRequest>;

  try {
    body = (await request.json()) as Partial<SignupRequest>;
  } catch {
    return NextResponse.json(
      { detail: "Send a valid JSON request body." },
      { status: 400 },
    );
  }

  const required = [
    body.company_name,
    body.company_slug,
    body.email,
    body.full_name,
    body.password,
  ];

  if (required.some((value) => typeof value !== "string")) {
    return NextResponse.json(
      { detail: "All signup fields are required." },
      { status: 400 },
    );
  }

  try {
    const result = await signup({
      company_name: body.company_name!.trim(),
      company_slug: body.company_slug!.trim(),
      email: body.email!.trim(),
      full_name: body.full_name!.trim(),
      password: body.password!,
    });
    await setSessionCookie(result.access_token, result.expires_in);

    return NextResponse.json({
      user: result.user,
      company: result.company,
      must_change_password: false,
    });
  } catch (error) {
    return authErrorResponse(error);
  }
}
