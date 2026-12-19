import type { Metadata } from "next";

import { PageHeader } from "@/components/dashboard/page-header";
import { KnowledgeBaseView } from "@/components/knowledge/knowledge-base-view";
import { Badge } from "@/components/ui/badge";
import { canManageKnowledgeBase } from "@/lib/permissions";
import { requireSession } from "@/lib/session";

export const metadata: Metadata = { title: "Knowledge Base" };

export default async function KnowledgeBasePage() {
  const session = await requireSession();
  const writer = canManageKnowledgeBase(session.role);

  return (
    <>
      <PageHeader
        title="Knowledge Base"
        description="The approved answers and documents that support your team."
        actions={writer ? undefined : <Badge variant="muted">Read only</Badge>}
      />

      <KnowledgeBaseView role={session.role} />
    </>
  );
}
