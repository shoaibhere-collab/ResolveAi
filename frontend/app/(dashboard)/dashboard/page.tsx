import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Inbox as InboxIcon,
  MessagesSquare,
} from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { PageHeader } from "@/components/dashboard/page-header";
import { RoleBadge, StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { listConversations, listKnowledgeDocuments, listUsers } from "@/lib/api-client";
import { canWrite } from "@/lib/permissions";
import { getSessionToken, requireSession } from "@/lib/session";
import { cn, formatDateTime } from "@/lib/utils";
import type { ConversationRead, ConversationStatus } from "@/types/api";

const AREAS = [
  {
    href: "/dashboard/inbox",
    label: "Inbox",
    description: "New messages ready to triage.",
    icon: InboxIcon,
  },
  {
    href: "/dashboard/conversations",
    label: "Conversations",
    description: "Every thread your team has seen.",
    icon: MessagesSquare,
  },
  {
    href: "/dashboard/knowledge-base",
    label: "Knowledge Base",
    description: "Approved answers for your team.",
    icon: BookOpen,
  },
];

const COLUMNS = ["Customer", "Subject", "Assignee", "Status", "Last update"];

const STATUS_LABELS: Record<ConversationStatus, string> = {
  open: "Open",
  pending: "Pending",
  closed: "Closed",
};

const STATUS_TONE: Record<
  ConversationStatus,
  "success" | "warning" | "neutral"
> = {
  open: "success",
  pending: "warning",
  closed: "neutral",
};

/** Count conversations created on each of the last seven days. */
function recentActivity(conversations: ConversationRead[]) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(today);
    date.setDate(today.getDate() - (6 - index));
    const count = conversations.filter((conversation) => {
      const created = new Date(conversation.created_at);
      return (
        created.getFullYear() === date.getFullYear() &&
        created.getMonth() === date.getMonth() &&
        created.getDate() === date.getDate()
      );
    }).length;

    return {
      label: new Intl.DateTimeFormat("en", { weekday: "short" }).format(date),
      count,
    };
  });
}

export default async function OverviewPage() {
  const session = await requireSession();
  const token = await getSessionToken();
  if (!token) redirect("/login");

  const [conversationPage, memberPage, documentPage] = await Promise.all([
    listConversations(token, { limit: 500 }),
    listUsers(token),
    listKnowledgeDocuments(token, { limit: 1 }),
  ]);

  const conversations = conversationPage.items;
  const total = conversationPage.total;
  const documentTotal = documentPage.total;
  const open = conversations.filter((item) => item.status === "open").length;
  const pending = conversations.filter((item) => item.status === "pending").length;
  const closed = conversations.filter((item) => item.status === "closed").length;
  const recent = conversations.slice(0, 5);
  const memberById = new Map(memberPage.items.map((member) => [member.id, member]));

  const firstName = session.user.full_name.split(/\s+/)[0] || "there";
  const writer = canWrite(session.role);

  const stats = [
    {
      label: "Conversations",
      value: String(total),
      note:
        total === 0
          ? "No customer threads yet"
          : `${open} open · ${pending} pending · ${closed} closed`,
      icon: MessagesSquare,
      featured: true,
    },
    {
      label: "Inbox",
      value: String(open),
      note:
        open === 0 ? "Nothing waiting for a reply" : "Open threads waiting for a reply",
      icon: InboxIcon,
      featured: false,
    },
    {
      label: "Knowledge base",
      value: String(documentTotal),
      note:
        documentTotal === 0
          ? "No documents indexed yet"
          : `${documentTotal} document${documentTotal === 1 ? "" : "s"} available`,
      icon: BookOpen,
      featured: false,
    },
  ];

  const activity = recentActivity(conversations);
  const activityTotal = activity.reduce((sum, day) => sum + day.count, 0);
  const activityMax = Math.max(4, ...activity.map((day) => day.count));
  const axis = [1, 0.75, 0.5, 0.25, 0].map((part) =>
    Math.round(activityMax * part),
  );

  return (
    <>
      <PageHeader
        title={`Welcome back, ${firstName}!`}
        description={`You are signed in to the ${session.company.name} workspace.`}
        actions={<RoleBadge role={session.role} />}
      />

      <div className="space-y-4 sm:space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          {stats.map((stat) => {
            const Icon = stat.icon;
            return (
              <div
                key={stat.label}
                className={cn(
                  "rounded-2xl border p-5",
                  stat.featured
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.03)]",
                )}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p
                      className={cn(
                        "text-xs",
                        stat.featured
                          ? "text-primary-foreground/60"
                          : "text-muted-foreground",
                      )}
                    >
                      {stat.label}
                    </p>
                    <p className="mt-2 text-[28px] leading-8 font-semibold tracking-[-0.03em] tabular-nums">
                      {stat.value}
                    </p>
                  </div>
                  <span
                    className={cn(
                      "grid size-9 shrink-0 place-items-center rounded-xl",
                      stat.featured
                        ? "bg-white/10 text-primary-foreground"
                        : "bg-muted text-muted-foreground",
                    )}
                  >
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                </div>
                <p
                  className={cn(
                    "mt-3 text-[11px]",
                    stat.featured
                      ? "text-primary-foreground/50"
                      : "text-muted-foreground",
                  )}
                >
                  {stat.note}
                </p>
              </div>
            );
          })}
        </div>

        <div className="grid gap-4 lg:grid-cols-5">
          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>Support activity</CardTitle>
              <div className="flex items-center gap-4 text-[11px] text-muted-foreground">
                <span className="flex items-center gap-1.5">
                  <span className="size-1.5 rounded-full bg-brand" />
                  Conversations
                </span>
              </div>
            </CardHeader>

            <div className="flex gap-3 px-5 pt-4 pb-5">
              <div className="flex h-52 flex-col justify-between pb-5 text-[10px] tabular-nums text-muted-foreground">
                {axis.map((tick, index) => (
                  <span key={`${tick}-${index}`}>{tick}</span>
                ))}
              </div>

              <div className="relative h-52 flex-1">
                <div className="absolute inset-x-0 top-0 flex h-[calc(100%-1.25rem)] flex-col justify-between">
                  {axis.map((tick, index) => (
                    <span
                      key={`${tick}-${index}`}
                      className="h-px w-full bg-border/70"
                    />
                  ))}
                </div>

                <div className="absolute inset-x-0 top-0 flex h-[calc(100%-1.25rem)] items-end gap-2">
                  {activity.map((day) => (
                    <div
                      key={day.label}
                      className="flex h-full flex-1 items-end justify-center"
                      title={`${day.count} conversations created on ${day.label}`}
                    >
                      <div
                        className="w-full max-w-8 rounded-t-md bg-brand/80"
                        style={{
                          height:
                            day.count === 0
                              ? "0%"
                              : `${Math.max(4, (day.count / activityMax) * 100)}%`,
                        }}
                      />
                    </div>
                  ))}
                </div>

                {activityTotal === 0 && (
                  <div className="absolute inset-x-0 top-[calc(50%-0.6rem)] flex justify-center">
                    <p className="rounded-full border border-border bg-card px-3 py-1 text-[11px] text-muted-foreground">
                      No activity in this period yet
                    </p>
                  </div>
                )}

                <div className="absolute inset-x-0 bottom-0 flex justify-between text-[10px] text-muted-foreground">
                  {activity.map((day) => (
                    <span key={day.label}>{day.label}</span>
                  ))}
                </div>
              </div>
            </div>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Workspace areas</CardTitle>
              <Link
                href="/dashboard/inbox"
                className="rounded-sm text-[11px] font-medium text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/30"
              >
                Open inbox
              </Link>
            </CardHeader>

            <ul className="divide-y divide-border border-t border-border">
              {AREAS.map((area) => {
                const Icon = area.icon;
                return (
                  <li key={area.href}>
                    <Link
                      href={area.href}
                      className="flex items-center gap-3 px-5 py-3.5 transition-colors hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:ring-inset focus-visible:outline-none"
                    >
                      <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                        <Icon className="size-4" aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-[13px] font-medium">
                          {area.label}
                        </span>
                        <span
                          className="mt-0.5 block truncate text-[11px] text-muted-foreground"
                          title={area.description}
                        >
                          {area.description}
                        </span>
                      </span>
                      <ArrowUpRight
                        className="size-3.5 shrink-0 text-muted-foreground/60"
                        aria-hidden="true"
                      />
                    </Link>
                  </li>
                );
              })}
            </ul>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Recent conversations</CardTitle>
            <div className="flex items-center gap-2">
              {!writer && (
                <span className="text-[11px] text-muted-foreground">
                  Read only
                </span>
              )}
              <Link
                href="/dashboard/conversations"
                className={cn(
                  buttonVariants({ variant: "outline", size: "sm" }),
                  "rounded-lg",
                )}
              >
                View all
              </Link>
            </div>
          </CardHeader>

          <div className="hidden overflow-x-auto border-t border-border sm:block">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="bg-muted/40 text-[11px] tracking-[0.04em] text-muted-foreground">
                  {COLUMNS.map((column) => (
                    <th
                      key={column}
                      scope="col"
                      className="px-5 py-2 font-medium"
                    >
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {recent.length > 0 ? (
                  recent.map((conversation) => (
                    <tr
                      key={conversation.id}
                      className="border-t border-border transition-colors hover:bg-muted/30"
                    >
                      <td className="max-w-44 truncate px-5 py-3 text-[13px]">
                        {memberById.get(conversation.user_id)?.full_name ??
                          "Customer"}
                      </td>
                      <td className="max-w-80 px-5 py-3">
                        <Link
                          href={`/dashboard/inbox?conversation=${conversation.id}`}
                          className="block truncate text-[13px] font-medium underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
                        >
                          {conversation.title}
                        </Link>
                      </td>
                      <td className="max-w-40 truncate px-5 py-3 text-[13px] text-muted-foreground">
                        {conversation.assigned_to_user_id
                          ? (memberById.get(conversation.assigned_to_user_id)
                              ?.full_name ?? "Team member")
                          : "Unassigned"}
                      </td>
                      <td className="px-5 py-3">
                        <StatusBadge tone={STATUS_TONE[conversation.status]}>
                          {STATUS_LABELS[conversation.status]}
                        </StatusBadge>
                      </td>
                      <td className="px-5 py-3 text-[12px] whitespace-nowrap text-muted-foreground">
                        {formatDateTime(conversation.updated_at)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={COLUMNS.length} className="px-5 py-10">
                      <div className="flex flex-col items-center text-center">
                        <span className="grid size-9 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                          <MessagesSquare
                            className="size-4"
                            aria-hidden="true"
                          />
                        </span>
                        <p className="mt-3 text-[13px] font-medium">
                          No conversations yet
                        </p>
                        <p className="mt-1 max-w-sm text-xs leading-5 text-muted-foreground">
                          New customer threads will appear here as soon as your
                          team receives them.
                        </p>
                        <Link
                          href="/dashboard/inbox"
                          className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-foreground underline-offset-4 hover:underline"
                        >
                          Go to the inbox
                          <ArrowRight className="size-3.5" aria-hidden="true" />
                        </Link>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="border-t border-border sm:hidden">
            {recent.length > 0 ? (
              <ul className="divide-y divide-border">
                {recent.map((conversation) => (
                  <li key={conversation.id}>
                    <Link
                      href={`/dashboard/inbox?conversation=${conversation.id}`}
                      className="block px-5 py-3 transition-colors hover:bg-muted/30 focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="truncate text-[13px] font-medium">
                          {conversation.title}
                        </span>
                        <StatusBadge tone={STATUS_TONE[conversation.status]}>
                          {STATUS_LABELS[conversation.status]}
                        </StatusBadge>
                      </span>
                      <span className="mt-1 block truncate text-[11px] text-muted-foreground">
                        {memberById.get(conversation.user_id)?.full_name ??
                          "Customer"}
                        {" · "}
                        {conversation.assigned_to_user_id
                          ? (memberById.get(conversation.assigned_to_user_id)
                              ?.full_name ?? "Unassigned")
                          : "Unassigned"}
                        {" · "}
                        {formatDateTime(conversation.updated_at)}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="px-5 py-8 text-center">
                <p className="text-[13px] font-medium">No conversations yet</p>
                <p className="mx-auto mt-1 max-w-xs text-xs leading-5 text-muted-foreground">
                  New customer threads will appear here once your team receives
                  them.
                </p>
              </div>
            )}
          </div>
        </Card>
      </div>
    </>
  );
}
