/**
 * Browser-side access to the knowledge base API.
 *
 * The backend token stays in an httpOnly cookie. The browser calls same-origin
 * route handlers under `/api/knowledge/*`, which attach the token.
 */

import type {
  KnowledgeDocumentListParams,
  KnowledgeDocumentRead,
  KnowledgeDocumentStatus,
  Page,
} from "@/types/api";

/** Error from a knowledge base route handler. */
export class KnowledgeApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "KnowledgeApiError";
    this.status = status;
  }
}

async function knowledgeRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(path, {
      ...init,
      headers: { Accept: "application/json", ...init.headers },
      credentials: "same-origin",
    });
  } catch {
    throw new KnowledgeApiError(
      "Could not reach the server. Check your connection and try again.",
      0,
    );
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    body = undefined;
  }

  if (!response.ok) {
    const detail = (body as { detail?: unknown } | undefined)?.detail;
    throw new KnowledgeApiError(
      typeof detail === "string" && detail.trim()
        ? detail
        : "Something went wrong. Please try again.",
      response.status,
    );
  }

  return body as T;
}

function buildQuery(
  params: Record<string, string | number | undefined>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

/** List documents with filters and pagination. */
export function fetchDocuments(
  params: KnowledgeDocumentListParams = {},
  signal?: AbortSignal,
): Promise<Page<KnowledgeDocumentRead>> {
  const query = buildQuery({
    status: params.status,
    search: params.search?.trim() || undefined,
    limit: params.limit,
    offset: params.offset,
  });
  return knowledgeRequest<Page<KnowledgeDocumentRead>>(
    `/api/knowledge/documents${query}`,
    { cache: "no-store", signal },
  );
}

/** Load one document. */
export function fetchDocument(
  documentId: string,
  signal?: AbortSignal,
): Promise<KnowledgeDocumentRead> {
  return knowledgeRequest<KnowledgeDocumentRead>(
    `/api/knowledge/documents/${encodeURIComponent(documentId)}`,
    { cache: "no-store", signal },
  );
}

/** Upload one PDF or TXT file with an optional title. */
export function uploadDocument(
  file: File,
  title?: string,
  signal?: AbortSignal,
): Promise<KnowledgeDocumentRead> {
  const form = new FormData();
  form.set("file", file, file.name);
  if (title?.trim()) form.set("title", title.trim());

  return knowledgeRequest<KnowledgeDocumentRead>(
    "/api/knowledge/documents",
    { method: "POST", body: form, signal },
  );
}

/** Delete one document. */
export function deleteDocument(documentId: string): Promise<void> {
  return knowledgeRequest<void>(
    `/api/knowledge/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" },
  );
}

/** Turn a knowledge base failure into short, useful text for the panel. */
export function knowledgeErrorMessage(
  error: unknown,
  action: "read" | "write" = "read",
): string {
  if (error instanceof KnowledgeApiError) {
    if (error.status === 401) return "Your session has expired. Sign in again.";
    if (error.status === 403) {
      return action === "write"
        ? "Your role cannot change the knowledge base."
        : "Your role cannot view these documents.";
    }
    if (error.status === 404) {
      return "This document is no longer available.";
    }
    if (error.status === 409) {
      return "A document with this title already exists.";
    }
    if (error.status === 413) {
      return "The file is too large. Choose a smaller file.";
    }
    if (error.status === 0) {
      return "Could not reach the server. Check your connection and try again.";
    }
    if (error.status >= 500) {
      return "The server is unavailable. Try again shortly.";
    }
    return error.message;
  }

  return "Something went wrong. Please try again.";
}

/** True when the failure means the caller may not change documents. */
export function isPermissionError(error: unknown): boolean {
  return error instanceof KnowledgeApiError && error.status === 403;
}

/** Human-readable label for a processing status. */
export const DOCUMENT_STATUS_LABELS: Record<KnowledgeDocumentStatus, string> = {
  pending: "Pending",
  indexed: "Indexed",
  failed: "Failed",
};

/** Display name of the file format. */
export function documentType(document: KnowledgeDocumentRead): string {
  const name = (document.original_filename ?? "").toLowerCase();
  if (document.content_type === "application/pdf" || name.endsWith(".pdf")) {
    return "PDF";
  }
  if (document.content_type === "text/plain" || name.endsWith(".txt")) {
    return "TXT";
  }
  return "File";
}

/** Format a byte count with one short unit. */
export function formatFileSize(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes)) {
    return "—";
  }
  if (bytes < 1024) return `${bytes} B`;

  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = units[0];
  for (let index = 1; index < units.length && value >= 1024; index += 1) {
    value /= 1024;
    unit = units[index];
  }
  const rounded = Number.isInteger(value) ? String(value) : value.toFixed(1);
  return `${rounded} ${unit}`;
}
