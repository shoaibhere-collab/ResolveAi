import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthShell } from "@/components/auth/auth-shell";
import { UpdatePasswordForm } from "@/components/auth/update-password-form";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { requireSession } from "@/lib/session";

export const metadata: Metadata = { title: "Update password" };

export default async function UpdatePasswordPage() {
  const session = await requireSession();
  if (!session.must_change_password && !session.user.must_change_password) {
    redirect("/dashboard");
  }

  return (
    <AuthShell
      title="Update your password"
      description="Your current password is too short. Choose a new password with 8 to 128 characters to continue."
      footer={<LogoutButton className="justify-center" />}
    >
      <UpdatePasswordForm />
    </AuthShell>
  );
}
