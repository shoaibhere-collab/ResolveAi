import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";
import { getSessionState } from "@/lib/session";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage() {
  const state = await getSessionState();
  if (state.status === "authenticated") redirect("/dashboard");

  return (
    <AuthShell
      title="Welcome back"
      description="Sign in with your company workspace to open the support console."
    >
      <LoginForm />
    </AuthShell>
  );
}
