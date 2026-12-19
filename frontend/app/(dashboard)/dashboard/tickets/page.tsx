import type { Metadata } from "next";

import { PageHeader } from "@/components/dashboard/page-header";
import { TicketsView } from "@/components/tickets/tickets-view";
import { Badge } from "@/components/ui/badge";
import { canWrite } from "@/lib/permissions";
import { requireSession } from "@/lib/session";

export const metadata: Metadata = { title: "Tickets" };

export default async function TicketsPage() {
  const session = await requireSession();

  return (
    <>
      <PageHeader
        title="Tickets"
        description="Review support tickets and get AI classification suggestions."
        actions={canWrite(session.role) ? undefined : <Badge variant="muted">Read only</Badge>}
      />
      <TicketsView role={session.role} />
    </>
  );
}
