import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthShell } from "@/components/auth/auth-shell";
import { SignupForm } from "@/components/auth/signup-form";
import { getSessionState } from "@/lib/session";

export const metadata: Metadata = { title: "Create a workspace" };

export default async function SignupPage() {
  const state = await getSessionState();
  if (state.status === "authenticated") redirect("/dashboard");

  return (
    <AuthShell
      title="Create your workspace"
      description="Set up a secure company workspace. You will be its first owner."
    >
      <SignupForm />
    </AuthShell>
  );
}
