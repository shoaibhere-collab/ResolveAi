import type { Metadata } from "next";

import { InboxView } from "@/components/inbox/inbox-view";
import { PageHeader } from "@/components/dashboard/page-header";
import { Badge } from "@/components/ui/badge";
import { canWrite } from "@/lib/permissions";
import { requireSession } from "@/lib/session";

export const metadata: Metadata = { title: "Inbox" };

export default async function InboxPage({
  searchParams,
}: {
  searchParams: Promise<{ conversation?: string | string[] }>;
}) {
  const session = await requireSession();
  const writer = canWrite(session.role);
  const requested = (await searchParams).conversation;
  const initialConversationId =
    typeof requested === "string" ? requested : undefined;

  return (
    <>
      <PageHeader
        title="Inbox"
        description="The shared queue for new customer messages in your company."
        actions={writer ? undefined : <Badge variant="muted">Read only</Badge>}
      />

      <InboxView
        role={session.role}
        initialConversationId={initialConversationId}
      />
    </>
  );
}
