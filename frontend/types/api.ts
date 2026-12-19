/** Response shapes for the ResolveAI backend API. */

export type HealthStatus = "ok";

/** Payload returned by `GET /health`. */
export interface HealthResponse {
  status: HealthStatus;
  service: string;
  version: string;
  environment: string;
}

export type UserRole = "owner" | "admin" | "agent" | "viewer";

/** A tenant. Mirrors `CompanyRead` on the backend. */
export interface CompanyRead {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

/** A user. The backend never returns a password or password hash. */
export interface UserRead {
  id: string;
  company_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  must_change_password?: boolean;
  created_at: string;
  updated_at: string;
}

/** Token response from `POST /auth/login` and `POST /auth/signup`. */
export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: UserRead;
  company: CompanyRead;
  must_change_password?: boolean;
}

/** Identity returned by `GET /auth/me`. */
export interface MeResponse {
  user: UserRead;
  company: CompanyRead;
  role: UserRole;
  must_change_password?: boolean;
}

/** User and company only; the access token stays in the httpOnly cookie. */
export interface SessionIdentity {
  user: UserRead;
  company: CompanyRead;
  must_change_password?: boolean;
}

export interface LoginRequest {
  company_slug: string;
  email: string;
  password: string;
}

export interface SignupRequest {
  company_name: string;
  company_slug: string;
  email: string;
  full_name: string;
  password: string;
}

/** One slice of a larger collection. Mirrors the backend `Page` schema. */
export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export type ConversationStatus = "open" | "pending" | "closed";

export type SenderType = "user" | "agent" | "system";

/** A support thread. Mirrors `ConversationRead`. */
export interface ConversationRead {
  id: string;
  company_id: string;
  user_id: string;
  assigned_to_user_id: string | null;
  title: string;
  status: ConversationStatus;
  created_at: string;
  updated_at: string;
}

/** A single message in a conversation. Mirrors `MessageRead`. */
export interface MessageRead {
  id: string;
  company_id: string;
  conversation_id: string;
  sender_type: SenderType;
  sender_user_id: string | null;
  content: string;
  created_at: string;
  updated_at: string;
}

/** Query filters for `GET /conversations`. */
export interface ConversationListParams {
  status?: ConversationStatus;
  search?: string;
  assigned_to_user_id?: string;
  limit?: number;
  offset?: number;
}

/** Payload for `PATCH /conversations/{id}`. */
export interface ConversationUpdateRequest {
  title?: string;
  status?: ConversationStatus;
  assigned_to_user_id?: string | null;
}

/** Suggested AI reply for a conversation. */
export interface ConversationAiReply {
  suggested_reply: string;
  reply?: string;
  answer?: string;
  sources?: Array<{
    chunk_id?: string | null;
    document_id?: string | null;
    title?: string | null;
    score?: number | null;
    content?: string | null;
  }>;
  source_references?: unknown[];
  intent?: string | null;
  detected_intent?: string | null;
  confidence?: number | null;
  handoff_recommended?: boolean;
  handoff?: boolean;
  language?: string;
  metadata?: Record<string, unknown>;
}

export type KnowledgeDocumentStatus = "pending" | "indexed" | "failed";

/** A knowledge document. Mirrors `KnowledgeDocumentRead` on the backend. */
export interface KnowledgeDocumentRead {
  id: string;
  company_id: string;
  title: string;
  content: string | null;
  source_url: string | null;
  status: KnowledgeDocumentStatus;
  original_filename: string | null;
  content_type: string | null;
  file_size: number | null;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

/** Query filters for `GET /knowledge-documents`. */
export interface KnowledgeDocumentListParams {
  status?: KnowledgeDocumentStatus;
  search?: string;
  limit?: number;
  offset?: number;
}

export type TicketStatus = "open" | "pending" | "resolved" | "closed";
export type TicketPriority = "low" | "normal" | "high" | "urgent";

/** A stored ticket. Mirrors `TicketRead` on the backend. */
export interface TicketRead {
  id: string;
  company_id: string;
  conversation_id: string | null;
  created_by_user_id: string | null;
  assigned_to_user_id: string | null;
  subject: string;
  description: string;
  status: TicketStatus;
  priority: TicketPriority;
  created_at: string;
  updated_at: string;
}

/** Query filters for `GET /tickets`. */
export interface TicketListParams {
  status?: TicketStatus;
  priority?: TicketPriority;
  limit?: number;
  offset?: number;
}

/** Read-only classification suggestion. Mirrors the classify route response. */
export interface TicketClassification {
  ticket_id: string;
  category: string;
  priority: TicketPriority;
  suggested_priority: TicketPriority;
  ticket_priority?: TicketPriority | null;
  base_priority?: TicketPriority | null;
  current_priority?: TicketPriority | null;
  original_priority?: TicketPriority | null;
  classified_priority?: TicketPriority | null;
  intent: string;
  language: string;
  language_variant: string;
  confidence: number;
  reasoning: string;
  reasoning_summary: string;
  needs_human_review: boolean;
  requires_human_review: boolean;
  human_review_required: boolean;
  assigned_to_user_id: string | null;
}

/** Payload for `PATCH /tickets/{id}`. */
export interface TicketUpdateRequest {
  status?: TicketStatus;
  priority?: TicketPriority;
  expected_priority?: TicketPriority;
  base_priority?: TicketPriority;
  current_priority?: TicketPriority;
  ticket_priority?: TicketPriority;
  classified_priority?: TicketPriority;
  from_priority?: TicketPriority;
  source_priority?: TicketPriority;
  original_priority?: TicketPriority;
  subject?: string;
  description?: string;
  assigned_to_user_id?: string | null;
}
