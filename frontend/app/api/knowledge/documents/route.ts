import { NextResponse } from "next/server";

import {
  listKnowledgeDocuments,
  uploadKnowledgeDocument,
} from "@/lib/api-client";
import { backendErrorResponse } from "@/lib/api-response";
import type { KnowledgeDocumentStatus } from "@/types/api";

import { getSessionToken, unauthorizedResponse } from "../../_shared";

const STATUSES = new Set<KnowledgeDocumentStatus>([
  "pending",
  "indexed",
  "failed",
]);

// The backend accepts files up to 10 MiB. Allow a small multipart overhead so
// a valid maximum-size file plus its boundary headers is still accepted.
export const MAX_UPLOAD_BODY_BYTES = 10 * 1024 * 1024 + 64 * 1024;

type BodyReadResult =
  | { kind: "ok"; body: Uint8Array | null }
  | { kind: "too_large" }
  | { kind: "invalid" };

async function readLimitedBody(request: Request): Promise<BodyReadResult> {
  const contentLength = request.headers.get("content-length");
  if (contentLength !== null) {
    const declared = Number(contentLength);
    if (!Number.isFinite(declared) || declared < 0) {
      return { kind: "invalid" };
    }
    if (declared > MAX_UPLOAD_BODY_BYTES) {
      return { kind: "too_large" };
    }
  }

  if (!request.body) {
    return { kind: "ok", body: null };
  }

  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      total += value.byteLength;
      if (total > MAX_UPLOAD_BODY_BYTES) {
        try {
          await reader.cancel();
        } catch {
          // Ignore cancellation errors; the size check already failed.
        }
        return { kind: "too_large" };
      }
      chunks.push(value);
    }
  } catch {
    return { kind: "invalid" };
  }

  const body = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return { kind: "ok", body };
}

async function parseMultipart(
  request: Request,
  body: Uint8Array | null,
): Promise<FormData> {
  if (body === null) return request.formData();
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  const copy = new Request(request.url || "http://localhost/", {
    method: "POST",
    headers,
    body: body as BodyInit,
  });
  return copy.formData();
}

function numberParam(value: string | null): number | undefined {
  if (value === null || value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

/** List the knowledge documents of the signed-in company. */
export async function GET(request: Request): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const search = new URL(request.url).searchParams;
  const status = search.get("status");
  const searchTerm = search.get("search")?.trim() ?? "";

  try {
    const page = await listKnowledgeDocuments(token, {
      status:
        status && STATUSES.has(status as KnowledgeDocumentStatus)
          ? (status as KnowledgeDocumentStatus)
          : undefined,
      search: searchTerm || undefined,
      limit: numberParam(search.get("limit")),
      offset: numberParam(search.get("offset")),
    });
    return NextResponse.json(page);
  } catch (error) {
    return backendErrorResponse(error);
  }
}

/** Upload one PDF or TXT file to the signed-in company. */
export async function POST(request: Request): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) return unauthorizedResponse();

  const read = await readLimitedBody(request);
  if (read.kind === "too_large") {
    return NextResponse.json(
      { detail: "The upload request is too large." },
      { status: 413 },
    );
  }
  if (read.kind === "invalid") {
    return NextResponse.json(
      { detail: "Send a PDF or TXT file." },
      { status: 400 },
    );
  }

  let form: FormData;
  try {
    form = await parseMultipart(request, read.body);
  } catch {
    return NextResponse.json(
      { detail: "Send a PDF or TXT file." },
      { status: 400 },
    );
  }

  const file = form.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json(
      { detail: "Send a PDF or TXT file." },
      { status: 400 },
    );
  }

  const forwarded = new FormData();
  forwarded.set("file", file, file.name);

  const title = form.get("title");
  if (typeof title === "string" && title.trim()) {
    forwarded.set("title", title.trim());
  }

  const sourceUrl = form.get("source_url");
  if (typeof sourceUrl === "string" && sourceUrl.trim()) {
    forwarded.set("source_url", sourceUrl.trim());
  }

  try {
    return NextResponse.json(
      await uploadKnowledgeDocument(token, forwarded),
      { status: 201 },
    );
  } catch (error) {
    return backendErrorResponse(error);
  }
}
