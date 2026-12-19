import type { Metadata } from "next";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { CopyButton } from "@/components/dashboard/copy-button";
import { DetailRow } from "@/components/dashboard/detail-row";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { PageHeader } from "@/components/dashboard/page-header";
import { RoleBadge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import {
  canManageWorkspace,
  ROLE_DESCRIPTIONS,
  ROLE_LABELS,
} from "@/lib/permissions";
import { requireSession } from "@/lib/session";
import { formatDate } from "@/lib/utils";

export const metadata: Metadata = { title: "Settings" };

const SECTIONS = [
  { href: "#workspace", label: "Workspace" },
  { href: "#account", label: "Account" },
  { href: "#security", label: "Security" },
];

function Section({
  id,
  title,
  description,
  children,
}: {
  id: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <Card id={id} className="scroll-mt-24 overflow-hidden">
      <div className="border-b border-border px-5 py-4">
        <h2
          id={`${id}-heading`}
          className="text-[13px] font-semibold tracking-[-0.01em] text-foreground"
        >
          {title}
        </h2>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">
          {description}
        </p>
      </div>
      <div className="px-5">{children}</div>
    </Card>
  );
}

export default async function SettingsPage() {
  const session = await requireSession();
  if (!canManageWorkspace(session.role)) redirect("/dashboard");

  return (
    <>
      <PageHeader
        title="Settings"
        description="Workspace details and the account that is signed in."
        actions={<RoleBadge role={session.role} />}
      />

      <div className="grid gap-5 lg:grid-cols-[176px_minmax(0,1fr)] lg:gap-8">
        <nav aria-label="Settings sections" className="hidden lg:block">
          <p className="px-3 pb-2 text-[10px] font-medium tracking-[0.08em] text-muted-foreground uppercase">
            On this page
          </p>
          <ul className="space-y-0.5">
            {SECTIONS.map((section) => (
              <li key={section.href}>
                <a
                  href={section.href}
                  className="block rounded-lg px-3 py-1.5 text-[13px] text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:outline-none"
                >
                  {section.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="max-w-2xl space-y-4">
          <Section
            id="workspace"
            title="Workspace"
            description="The tenant that owns all conversations and documents."
          >
            <dl className="divide-y divide-border">
              <DetailRow label="Name">{session.company.name}</DetailRow>
              <DetailRow label="Slug">
                <code className="rounded-md bg-muted px-1.5 py-0.5 font-mono text-xs text-muted-foreground">
                  /{session.company.slug}
                </code>
              </DetailRow>
              <DetailRow label="Created">
                {formatDate(session.company.created_at)}
              </DetailRow>
              <DetailRow label="Company ID">
                <code className="max-w-40 truncate font-mono text-xs text-muted-foreground sm:max-w-64">
                  {session.company.id}
                </code>
                <CopyButton value={session.company.id} label="Copy company ID" />
              </DetailRow>
            </dl>
          </Section>

          <Section
            id="account"
            title="Account"
            description="The identity from your verified session token."
          >
            <dl className="divide-y divide-border">
              <DetailRow label="Name">{session.user.full_name}</DetailRow>
              <DetailRow label="Email">
                <span className="truncate">{session.user.email}</span>
              </DetailRow>
              <DetailRow label="Role">
                <span>{ROLE_LABELS[session.role]}</span>
                <RoleBadge role={session.role} />
              </DetailRow>
              <DetailRow label="Permissions">
                <span className="text-left text-[13px] font-normal text-muted-foreground sm:text-right">
                  {ROLE_DESCRIPTIONS[session.role]}
                </span>
              </DetailRow>
            </dl>
          </Section>

          <Section
            id="security"
            title="Security"
            description="Your access token is stored in an httpOnly cookie. Browser scripts never see it."
          >
            <div className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="text-[13px] font-medium">Current session</p>
                <p className="mt-0.5 truncate text-xs text-muted-foreground">
                  {session.user.email}
                </p>
              </div>
              <LogoutButton className="w-auto justify-center rounded-lg border border-border px-3 py-1.5 text-foreground hover:bg-muted sm:h-9" />
            </div>
          </Section>
        </div>
      </div>
    </>
  );
}
