"use client";

import { Loader2 } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthClientError, loginRequest } from "@/lib/auth-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { FormAlert } from "./form-alert";
import { PasswordField } from "./password-field";

type Errors = Partial<Record<"company" | "email" | "password", string>>;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function validate(
  company: string,
  email: string,
  password: string,
): Errors {
  const errors: Errors = {};
  if (!company.trim()) errors.company = "Enter your workspace slug.";
  else if (!SLUG_PATTERN.test(company.trim()))
    errors.company = "Use lowercase letters, numbers and hyphens only.";

  if (!email.trim()) errors.email = "Enter your email address.";
  else if (!EMAIL_PATTERN.test(email.trim()))
    errors.email = "Enter a valid email address.";

  if (!password) errors.password = "Enter your password.";
  return errors;
}

export function LoginForm() {
  const router = useRouter();
  const [company, setCompany] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate(company, email, password);
    setErrors(nextErrors);
    setFormError(null);
    if (Object.keys(nextErrors).length > 0) return;

    setPending(true);
    try {
      const result = await loginRequest({
        company_slug: company.trim(),
        email: email.trim(),
        password,
      });
      const mustChange =
        result.must_change_password || result.user.must_change_password;
      router.replace(mustChange ? "/update-password" : "/dashboard");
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

        <div className="space-y-1.5">
          <Label htmlFor="company">Workspace slug</Label>
          <Input
            id="company"
            name="company"
            value={company}
            onChange={(event) => setCompany(event.target.value)}
            placeholder="acme"
            autoComplete="organization"
            autoCapitalize="none"
            spellCheck={false}
            disabled={pending}
            aria-invalid={Boolean(errors.company)}
            aria-describedby={errors.company ? "company-error" : "company-hint"}
            required
          />
          {errors.company ? (
            <p id="company-error" className="text-xs text-destructive">
              {errors.company}
            </p>
          ) : (
            <p id="company-hint" className="text-xs text-muted-foreground">
              The short name of your company workspace.
            </p>
          )}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            name="email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@company.com"
            autoComplete="email"
            disabled={pending}
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? "email-error" : undefined}
            required
          />
          {errors.email && (
            <p id="email-error" className="text-xs text-destructive">
              {errors.email}
            </p>
          )}
        </div>

        <PasswordField
          id="password"
          label="Password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          error={errors.password}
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
          {pending ? "Signing in…" : "Sign in"}
        </Button>
      </form>

      <p className="mt-6 text-center text-[13px] text-muted-foreground">
        New to ResolveAI?{" "}
        <Link
          href="/signup"
          className="font-medium text-foreground underline underline-offset-4 decoration-border hover:decoration-foreground"
        >
          Create a workspace
        </Link>
      </p>
    </motion.div>
  );
}
