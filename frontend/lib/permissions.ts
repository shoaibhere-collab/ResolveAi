import type { UserRole } from "@/types/api";

/** Roles that can change workspace settings and the team. */
export function canManageWorkspace(role: UserRole): boolean {
  return role === "owner" || role === "admin";
}

/** Roles that can create content and reply to customers. */
export function canWrite(role: UserRole): boolean {
  return role === "owner" || role === "admin" || role === "agent";
}

/** Roles that can upload or delete knowledge documents. */
export function canManageKnowledgeBase(role: UserRole): boolean {
  return role === "owner" || role === "admin";
}

/** Human-readable role name for labels and screen readers. */
export const ROLE_LABELS: Record<UserRole, string> = {
  owner: "Owner",
  admin: "Admin",
  agent: "Agent",
  viewer: "Viewer",
};

/** Short description of what each role can do. */
export const ROLE_DESCRIPTIONS: Record<UserRole, string> = {
  owner: "Full access to the workspace, billing and team settings.",
  admin: "Manages the team, settings and all support content.",
  agent: "Replies to customers and maintains the knowledge base.",
  viewer: "Read-only access to conversations and the knowledge base.",
};
