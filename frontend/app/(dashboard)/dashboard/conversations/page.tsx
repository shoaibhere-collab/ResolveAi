import type { Metadata } from "next";

import { PageHeader } from "@/components/dashboard/page-header";
import { ConversationsView } from "@/components/inbox/conversations-view";
import { Badge } from "@/components/ui/badge";
import { canWrite } from "@/lib/permissions";
import { requireSession } from "@/lib/session";

export const metadata: Metadata = { title: "Conversations" };

export default async function ConversationsPage() {
  const session = await requireSession();
  const writer = canWrite(session.role);

  return (
    <>
      <PageHeader
        title="Conversations"
        description="Every support thread for your company, with its history and status."
        actions={writer ? undefined : <Badge variant="muted">Read only</Badge>}
      />

      <ConversationsView />
    </>
  );
}
