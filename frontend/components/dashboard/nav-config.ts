import {
  BookOpen,
  Inbox,
  LayoutDashboard,
  MessagesSquare,
  Settings,
  Ticket,
  type LucideIcon,
} from "lucide-react";

import { canManageWorkspace } from "@/lib/permissions";
import type { UserRole } from "@/types/api";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  adminOnly?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/inbox", label: "Inbox", icon: Inbox },
  { href: "/dashboard/conversations", label: "Conversations", icon: MessagesSquare },
  { href: "/dashboard/tickets", label: "Tickets", icon: Ticket },
  { href: "/dashboard/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { href: "/dashboard/settings", label: "Settings", icon: Settings, adminOnly: true },
];

/** Navigation the current role may see. */
export function navForRole(role: UserRole): NavItem[] {
  return NAV_ITEMS.filter(
    (item) => !item.adminOnly || canManageWorkspace(role),
  );
}

/** Page title for the header, based on the current pathname. */
export function titleForPath(pathname: string): string {
  const match = [...NAV_ITEMS]
    .sort((a, b) => b.href.length - a.href.length)
    .find(
      (item) =>
        pathname === item.href ||
        (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`)),
    );
  return match?.label ?? "Dashboard";
}
