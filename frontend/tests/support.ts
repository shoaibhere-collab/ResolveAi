import { vi } from "vitest";

export interface FetchCall {
  url: string;
  init?: RequestInit;
}

export interface FetchResult {
  status?: number;
  body?: unknown;
}

export type FetchHandler = (url: string, init?: RequestInit) => FetchResult;

/**
 * Replace global fetch with a small router. The app only talks to same-origin
 * `/api/inbox/*` routes, so a URL-based handler is enough for these tests.
 */
export function stubFetch(handler: FetchHandler): FetchCall[] {
  const calls: FetchCall[] = [];

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      calls.push({ url, init });
      const { status = 200, body } = handler(url, init);
      return {
        ok: status >= 200 && status < 300,
        status,
        json: async () => body,
      } as unknown as Response;
    }),
  );

  return calls;
}

/** Parse the JSON body of a recorded call. */
export function requestBody(call: FetchCall | undefined): unknown {
  if (!call?.init?.body) return undefined;
  return JSON.parse(String(call.init.body)) as unknown;
}

export const COMPANY_ID = "company-1";

export const OWNER = {
  id: "owner-1",
  company_id: COMPANY_ID,
  email: "owner@acme.test",
  full_name: "Acme Owner",
  role: "owner" as const,
  is_active: true,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

export const AGENT = {
  id: "agent-1",
  company_id: COMPANY_ID,
  email: "agent@acme.test",
  full_name: "Ada Agent",
  role: "agent" as const,
  is_active: true,
  created_at: "2026-12-01T10:01:00Z",
  updated_at: "2026-12-01T10:01:00Z",
};

export const VIEWER = {
  id: "viewer-1",
  company_id: COMPANY_ID,
  email: "viewer@acme.test",
  full_name: "Vic Viewer",
  role: "viewer" as const,
  is_active: true,
  created_at: "2026-12-01T10:02:00Z",
  updated_at: "2026-12-01T10:02:00Z",
};

export const CONVERSATION = {
  id: "conv-1",
  company_id: COMPANY_ID,
  user_id: OWNER.id,
  assigned_to_user_id: null,
  title: "Login help",
  status: "open" as const,
  created_at: "2026-12-10T09:00:00Z",
  updated_at: "2026-12-10T09:30:00Z",
};

export const MESSAGE = {
  id: "message-1",
  company_id: COMPANY_ID,
  conversation_id: CONVERSATION.id,
  sender_type: "user" as const,
  sender_user_id: OWNER.id,
  content: "I need help with billing",
  created_at: "2026-12-10T09:05:00Z",
  updated_at: "2026-12-10T09:05:00Z",
};

export const NEW_MESSAGE = {
  id: "message-2",
  company_id: COMPANY_ID,
  conversation_id: CONVERSATION.id,
  sender_type: "agent" as const,
  sender_user_id: AGENT.id,
  content: "We are on it.",
  created_at: "2026-12-10T09:35:00Z",
  updated_at: "2026-12-10T09:35:00Z",
};

export const KNOWLEDGE_DOCUMENT = {
  id: "doc-1",
  company_id: COMPANY_ID,
  title: "Refund policy",
  content: null,
  source_url: null,
  status: "indexed" as const,
  original_filename: "refund-policy.txt",
  content_type: "text/plain",
  file_size: 2048,
  chunk_count: 3,
  error_message: null,
  created_at: "2026-12-11T09:00:00Z",
  updated_at: "2026-12-11T09:05:00Z",
};

export const FAILED_DOCUMENT = {
  id: "doc-2",
  company_id: COMPANY_ID,
  title: "Broken scan",
  content: null,
  source_url: null,
  status: "failed" as const,
  original_filename: "broken.pdf",
  content_type: "application/pdf",
  file_size: 512,
  chunk_count: 0,
  error_message: "The PDF could not be read.",
  created_at: "2026-12-11T09:10:00Z",
  updated_at: "2026-12-11T09:10:00Z",
};

export const TICKET = {
  id: "ticket-1",
  company_id: COMPANY_ID,
  conversation_id: null,
  created_by_user_id: OWNER.id,
  assigned_to_user_id: null,
  subject: "Refund for duplicate charge",
  description: "The customer was charged twice and wants a refund.",
  status: "open" as const,
  priority: "normal" as const,
  created_at: "2026-12-12T09:00:00Z",
  updated_at: "2026-12-12T09:05:00Z",
};

export const LOW_REVIEW_TICKET = {
  ...TICKET,
  id: "ticket-2",
  subject: "Maybe something",
  description: "not sure",
  priority: "normal" as const,
};

export const CLASSIFICATION = {
  ticket_id: TICKET.id,
  category: "refund",
  priority: "high" as const,
  suggested_priority: "high" as const,
  intent: "refund",
  language: "en",
  language_variant: "english",
  confidence: 0.9,
  reasoning: "Matched refund signals under refund; priority set to high.",
  reasoning_summary: "Matched refund signals under refund; priority set to high.",
  needs_human_review: false,
  requires_human_review: false,
  human_review_required: false,
  assigned_to_user_id: null,
};

export const LOW_REVIEW_CLASSIFICATION = {
  ticket_id: LOW_REVIEW_TICKET.id,
  category: "general_inquiry",
  priority: "normal" as const,
  suggested_priority: "normal" as const,
  intent: "general_inquiry",
  language: "en",
  language_variant: "english",
  confidence: 0.2,
  reasoning: "No strong category signals found; sent to human review without assignment.",
  reasoning_summary: "No strong category signals found; sent to human review without assignment.",
  needs_human_review: true,
  requires_human_review: true,
  human_review_required: true,
  assigned_to_user_id: null,
};

export function page<T>(items: T[], total = items.length) {
  return { items, total, limit: 20, offset: 0 };
}
