import { NextResponse } from "next/server";

import { ApiError, apiErrorMessage } from "@/lib/api-client";

function listDetail(detail: unknown): string | undefined {
  if (!Array.isArray(detail)) return undefined;

  const messages = detail
    .map((item) => {
      if (typeof item !== "object" || item === null) return null;
      const message = (item as { msg?: unknown }).msg;
      return typeof message === "string" ? message : null;
    })
    .filter((message): message is string => Boolean(message));

  return messages.length > 0 ? messages.join(" ") : undefined;
}

/** Turn a backend client failure into a small JSON response. */
export function backendErrorResponse(error: unknown): NextResponse {
  if (error instanceof ApiError) {
    const details = error.details as { detail?: unknown } | undefined;
    const detail =
      (typeof details?.detail === "string" && details.detail) ||
      listDetail(details?.detail) ||
      apiErrorMessage(error);

    const status =
      error.status >= 400 && error.status < 500
        ? error.status
        : error.isNetworkError
          ? 503
          : 502;

    return NextResponse.json({ detail }, { status });
  }

  return NextResponse.json(
    { detail: "Something went wrong. Please try again." },
    { status: 500 },
  );
}
