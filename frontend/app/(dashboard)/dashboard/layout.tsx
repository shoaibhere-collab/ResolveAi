import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { AppShell } from "@/components/dashboard/app-shell";
import { ServiceUnavailable } from "@/components/dashboard/service-unavailable";
import { getSessionState } from "@/lib/session";

export default async function DashboardLayout({
  children,
}: {
  children: ReactNode;
}) {
  const state = await getSessionState();

  if (state.status === "unavailable") {
    return <ServiceUnavailable />;
  }

  if (state.status === "anonymous") {
    redirect("/login");
  }

  if (state.session.must_change_password || state.session.user.must_change_password) {
    redirect("/update-password");
  }

  return <AppShell session={state.session}>{children}</AppShell>;
}
