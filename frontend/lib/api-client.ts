/**
 * Centralized, typed client for the ResolveAI backend.
 *
 * This is the only module that knows how to reach the API. Components must not
 * call `fetch` directly, so base-URL handling and error normalization stay in
 * one place.
 *
 * The backend base URL comes from NEXT_PUBLIC_API_BASE_URL and is never
 * hardcoded. No credentials or secrets belong in the frontend bundle.
 */

import type {
  AuthResponse,
  ConversationListParams,
  ConversationRead,
  ConversationUpdateRequest,
  HealthResponse,
  KnowledgeDocumentListParams,
  KnowledgeDocumentRead,
  LoginRequest,
  MeResponse,
  MessageRead,
  Page,
  SignupRequest,
  TicketClassification,
  TicketListParams,
  TicketRead,
  TicketUpdateRequest,
  UserRead,
} from "@/types/api";

/** Thrown when the client is missing or given invalid configuration. */
export class ApiConfigError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiConfigError";
  }
}

/** Thrown for network failures and for non-2xx responses. */
export class ApiError extends Error {
  /** HTTP status, or 0 when the request never reached the server. */
  readonly status: number;
  /** Parsed error body from the API, when one was returned. */
  readonly details?: unknown;
  /** True when the failure was a transport error rather than an HTTP status. */
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options: { status: number; details?: unknown; isNetworkError?: boolean },
  ) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.details = options.details;
    this.isNetworkError = options.isNetworkError ?? false;
  }
}

/**
 * Resolve the configured API base URL.
 *
 * Read lazily (not at module load) so a missing variable surfaces as a handled
 * error in the UI instead of a build-time crash.
 */
function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL;

  if (!raw || raw.trim() === "") {
    throw new ApiConfigError(
      "NEXT_PUBLIC_API_BASE_URL is not set. Add it to frontend/.env.local.",
    );
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new ApiConfigError(
      `NEXT_PUBLIC_API_BASE_URL is not a valid absolute URL: "${raw}".`,
    );
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new ApiConfigError(
      `NEXT_PUBLIC_API_BASE_URL must use http or https, got "${parsed.protocol}".`,
    );
  }

  return raw.replace(/\/+$/, "");
}

/** Build a URL under the versioned API base, e.g. `apiUrl("/conversations")`. */
export function apiUrl(path: string): string {
  const base = getApiBaseUrl();
  const suffix = path.startsWith("/") ? path : `/${path}`;
  return `${base}${suffix}`;
}

/**
 * Build a URL at the service root, ignoring the API version segment.
 *
 * Operational endpoints such as `/health` live at the root so monitors can
 * reach them without knowing the API version.
 */
export function serviceUrl(path: string): string {
  const origin = new URL(getApiBaseUrl()).origin;
  const suffix = path.startsWith("/") ? path : `/${path}`;
  return `${origin}${suffix}`;
}

async function parseBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return undefined;

  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

/**
 * Perform a request and return the parsed JSON body.
 *
 * Every failure path is converted to an ApiError: transport failures get
 * status 0 and `isNetworkError: true`; non-2xx responses carry the real status
 * and any error body the API returned.
 */
export async function request<T>(
  url: string,
  init: RequestInit = {},
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(url, {
      ...init,
      headers: { Accept: "application/json", ...init.headers },
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") {
      throw cause;
    }

    throw new ApiError(
      "Could not reach the ResolveAI API. Is the backend running?",
      { status: 0, isNetworkError: true, details: cause },
    );
  }

  if (!response.ok) {
    const details = await parseBody(response);
    throw new ApiError(
      `API request failed with status ${response.status}.`,
      { status: response.status, details },
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const body = await parseBody(response);
  if (body === undefined) {
    throw new ApiError("API returned an empty response body.", {
      status: response.status,
    });
  }

  return body as T;
}

/** Fetch backend health. Throws ApiError or ApiConfigError on failure. */
export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return request<HealthResponse>(serviceUrl("/health"), { signal });
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(apiUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
}

/** Log in to one company. Server-side use only; the token must stay private. */
export function login(payload: LoginRequest): Promise<AuthResponse> {
  return postJson<AuthResponse>("/auth/login", payload);
}

/** Register a company and its first owner. Server-side use only. */
export function signup(payload: SignupRequest): Promise<AuthResponse> {
  return postJson<AuthResponse>("/auth/signup", payload);
}

/** Revoke all access tokens for this user. Server-side use only. */
export function logout(token: string): Promise<void> {
  return request<void>(apiUrl("/auth/logout"), {
    method: "POST",
    headers: authorizedHeaders(token),
    cache: "no-store",
  });
}

/** Verify a token and return its identity. Server-side use only. */
export function getMe(
  token: string,
  signal?: AbortSignal,
): Promise<MeResponse> {
  return request<MeResponse>(apiUrl("/auth/me"), {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal,
  });
}

/** Set a new password for the authenticated user. Server-side use only. */
export function updatePassword(
  token: string,
  newPassword: string,
): Promise<MeResponse> {
  return request<MeResponse>(apiUrl("/auth/update-password"), {
    method: "POST",
    headers: {
      ...authorizedHeaders(token),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ new_password: newPassword }),
    cache: "no-store",
  });
}

function authorizedHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

/** Build a query string, skipping empty values. */
function queryString(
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

/** List conversations in the token's company. Server-side use only. */
export function listConversations(
  token: string,
  params: ConversationListParams = {},
  signal?: AbortSignal,
): Promise<Page<ConversationRead>> {
  const query = queryString({
    status: params.status,
    search: params.search?.trim() || undefined,
    assigned_to_user_id: params.assigned_to_user_id,
    limit: params.limit,
    offset: params.offset,
  });
  return request<Page<ConversationRead>>(apiUrl(`/conversations${query}`), {
    headers: authorizedHeaders(token),
    cache: "no-store",
    signal,
  });
}

/** Read one conversation. Server-side use only. */
export function getConversation(
  token: string,
  conversationId: string,
  signal?: AbortSignal,
): Promise<ConversationRead> {
  return request<ConversationRead>(
    apiUrl(`/conversations/${encodeURIComponent(conversationId)}`),
    { headers: authorizedHeaders(token), cache: "no-store", signal },
  );
}

/** List messages of a conversation, oldest first. Server-side use only. */
export function listConversationMessages(
  token: string,
  conversationId: string,
  params: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<Page<MessageRead>> {
  const query = queryString({ limit: params.limit, offset: params.offset });
  return request<Page<MessageRead>>(
    apiUrl(`/conversations/${encodeURIComponent(conversationId)}/messages${query}`),
    { headers: authorizedHeaders(token), cache: "no-store", signal },
  );
}

/** Suggest an AI reply without sending it. Server-side only. */
export function suggestConversationReply(
  token: string,
  conversationId: string,
): Promise<unknown> {
  return request<unknown>(
    apiUrl(`/conversations/${encodeURIComponent(conversationId)}/ai-reply`),
    {
      method: "POST",
      headers: authorizedHeaders(token),
      cache: "no-store",
    },
  );
}

/** Send an agent reply. The sender comes from the token. Server-side only. */
export function sendConversationMessage(
  token: string,
  conversationId: string,
  content: string,
): Promise<MessageRead> {
  return request<MessageRead>(
    apiUrl(`/conversations/${encodeURIComponent(conversationId)}/messages`),
    {
      method: "POST",
      headers: {
        ...authorizedHeaders(token),
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ content }),
      cache: "no-store",
    },
  );
}

/** Change a conversation's status, title or assignee. Server-side only. */
export function updateConversation(
  token: string,
  conversationId: string,
  payload: ConversationUpdateRequest,
): Promise<ConversationRead> {
  return request<ConversationRead>(
    apiUrl(`/conversations/${encodeURIComponent(conversationId)}`),
    {
      method: "PATCH",
      headers: {
        ...authorizedHeaders(token),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      cache: "no-store",
    },
  );
}

/** List the members of the token's company. Server-side use only. */
export function listUsers(
  token: string,
  signal?: AbortSignal,
): Promise<Page<UserRead>> {
  return request<Page<UserRead>>(apiUrl("/users?limit=500"), {
    headers: authorizedHeaders(token),
    cache: "no-store",
    signal,
  });
}

/** List knowledge documents in the token's company. Server-side use only. */
export function listKnowledgeDocuments(
  token: string,
  params: KnowledgeDocumentListParams = {},
  signal?: AbortSignal,
): Promise<Page<KnowledgeDocumentRead>> {
  const query = queryString({
    status: params.status,
    search: params.search?.trim() || undefined,
    limit: params.limit,
    offset: params.offset,
  });
  return request<Page<KnowledgeDocumentRead>>(
    apiUrl(`/knowledge-documents${query}`),
    { headers: authorizedHeaders(token), cache: "no-store", signal },
  );
}

/** Read one knowledge document. Server-side use only. */
export function getKnowledgeDocument(
  token: string,
  documentId: string,
  signal?: AbortSignal,
): Promise<KnowledgeDocumentRead> {
  return request<KnowledgeDocumentRead>(
    apiUrl(`/knowledge-documents/${encodeURIComponent(documentId)}`),
    { headers: authorizedHeaders(token), cache: "no-store", signal },
  );
}

/**
 * Upload one PDF or TXT file. The browser sets the multipart boundary, so no
 * Content-Type header is sent here. Server-side use only.
 */
export function uploadKnowledgeDocument(
  token: string,
  form: FormData,
  signal?: AbortSignal,
): Promise<KnowledgeDocumentRead> {
  return request<KnowledgeDocumentRead>(apiUrl("/knowledge-documents"), {
    method: "POST",
    headers: authorizedHeaders(token),
    body: form,
    cache: "no-store",
    signal,
  });
}

/** Delete one knowledge document. Server-side use only. */
export function deleteKnowledgeDocument(
  token: string,
  documentId: string,
): Promise<void> {
  return request<void>(
    apiUrl(`/knowledge-documents/${encodeURIComponent(documentId)}`),
    { method: "DELETE", headers: authorizedHeaders(token), cache: "no-store" },
  );
}

/** List tickets in the token's company. Server-side use only. */
export function listTickets(
  token: string,
  params: TicketListParams = {},
  signal?: AbortSignal,
): Promise<Page<TicketRead>> {
  const query = queryString({
    status: params.status,
    priority: params.priority,
    limit: params.limit,
    offset: params.offset,
  });
  return request<Page<TicketRead>>(apiUrl(`/tickets${query}`), {
    headers: authorizedHeaders(token),
    cache: "no-store",
    signal,
  });
}

/** Ask for a read-only ticket classification. Server-side use only. */
export function classifyTicket(
  token: string,
  ticketId: string,
  signal?: AbortSignal,
): Promise<TicketClassification> {
  return request<TicketClassification>(
    apiUrl(`/tickets/${encodeURIComponent(ticketId)}/classify`),
    {
      method: "POST",
      headers: { ...authorizedHeaders(token), "Content-Type": "application/json" },
      cache: "no-store",
      signal,
    },
  );
}

/** Apply an approved ticket change. Server-side use only. */
export function updateTicket(
  token: string,
  ticketId: string,
  payload: TicketUpdateRequest,
): Promise<TicketRead> {
  return request<TicketRead>(
    apiUrl(`/tickets/${encodeURIComponent(ticketId)}`),
    {
      method: "PATCH",
      headers: {
        ...authorizedHeaders(token),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      cache: "no-store",
    },
  );
}

/** Read the backend detail from an error and turn it into user-facing text. */
export function apiErrorMessage(error: unknown): string {
  if (error instanceof ApiConfigError) {
    return "The API URL is not configured. Add NEXT_PUBLIC_API_BASE_URL.";
  }

  if (error instanceof ApiError) {
    const details = error.details as { detail?: unknown } | undefined;
    const detail = details?.detail;

    if (typeof detail === "string" && detail.trim()) return detail;

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => {
          if (typeof item !== "object" || item === null) return null;
          const message = (item as { msg?: unknown }).msg;
          return typeof message === "string" ? message : null;
        })
        .filter((message): message is string => Boolean(message));
      if (messages.length > 0) return messages.join(" ");
    }

    if (error.isNetworkError) {
      return "Could not reach the ResolveAI API. Check that the backend is running.";
    }
    if (error.status === 401) {
      return "The email, password or workspace is not correct.";
    }
    if (error.status === 409) {
      return "That workspace or email is already in use.";
    }
    if (error.status >= 500) {
      return "The ResolveAI API is unavailable. Try again shortly.";
    }
  }

  return "Something went wrong. Please try again.";
}
