"use client";

import { Loader2 } from "lucide-react";
import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { AuthClientError, updatePasswordRequest } from "@/lib/auth-client";

import { FormAlert } from "./form-alert";
import { PasswordField } from "./password-field";

type Errors = Partial<Record<"password" | "confirm", string>>;

function validate(password: string, confirm: string): Errors {
  const errors: Errors = {};
  if (!password) errors.password = "Enter a new password.";
  else if (password.length < 8) errors.password = "Use at least 8 characters.";
  else if (password.length > 128)
    errors.password = "Use no more than 128 characters.";
  if (!confirm) errors.confirm = "Repeat your new password.";
  else if (confirm !== password)
    errors.confirm = "The passwords do not match.";
  return errors;
}

export function UpdatePasswordForm() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate(password, confirm);
    setErrors(nextErrors);
    setFormError(null);
    if (Object.keys(nextErrors).length > 0) return;

    setPending(true);
    try {
      await updatePasswordRequest({ new_password: password });
      router.replace("/login");
      router.refresh();
    } catch (error) {
      setFormError(
        error instanceof AuthClientError
          ? error.message
          : "Something went wrong. Please try again.",
      );
      setPending(false);
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {formError && <FormAlert message={formError} />}

        <PasswordField
          id="new-password"
          label="New password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          error={errors.password}
          hint="Use 8 to 128 characters."
          disabled={pending}
        />

        <PasswordField
          id="confirm-new-password"
          label="Confirm new password"
          value={confirm}
          onChange={setConfirm}
          autoComplete="new-password"
          error={errors.confirm}
          disabled={pending}
        />

        <Button
          type="submit"
          size="lg"
          className="w-full"
          disabled={pending}
          aria-busy={pending}
        >
          {pending && (
            <Loader2 className="size-4 animate-spin" aria-hidden="true" />
          )}
          {pending ? "Updating password…" : "Update password"}
        </Button>
      </form>
    </motion.div>
  );
}
