"use client";

import { Loader2 } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthClientError, signupRequest } from "@/lib/auth-client";
import { slugify } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { FormAlert } from "./form-alert";
import { PasswordField } from "./password-field";

type Field =
  | "companyName"
  | "slug"
  | "fullName"
  | "email"
  | "password"
  | "confirm";

type Errors = Partial<Record<Field, string>>;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function validate(values: {
  companyName: string;
  slug: string;
  fullName: string;
  email: string;
  password: string;
  confirm: string;
}): Errors {
  const errors: Errors = {};

  if (!values.companyName.trim())
    errors.companyName = "Enter your company name.";

  if (!values.slug.trim()) errors.slug = "Choose a workspace slug.";
  else if (!SLUG_PATTERN.test(values.slug.trim()))
    errors.slug = "Use lowercase letters, numbers and hyphens only.";

  if (!values.fullName.trim()) errors.fullName = "Enter your full name.";

  if (!values.email.trim()) errors.email = "Enter your email address.";
  else if (!EMAIL_PATTERN.test(values.email.trim()))
    errors.email = "Enter a valid email address.";

  if (!values.password) errors.password = "Create a password.";
  else if (values.password.length < 8)
    errors.password = "Use at least 8 characters.";

  if (!values.confirm) errors.confirm = "Repeat your password.";
  else if (values.confirm !== values.password)
    errors.confirm = "The passwords do not match.";

  return errors;
}

export function SignupForm() {
  const router = useRouter();
  const [companyName, setCompanyName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugEdited, setSlugEdited] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  function handleCompanyName(value: string) {
    setCompanyName(value);
    if (!slugEdited) setSlug(slugify(value));
  }

  function handleSlug(value: string) {
    setSlugEdited(true);
    setSlug(slugify(value));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate({
      companyName,
      slug,
      fullName,
      email,
      password,
      confirm,
    });
    setErrors(nextErrors);
    setFormError(null);
    if (Object.keys(nextErrors).length > 0) return;

    setPending(true);
    try {
      await signupRequest({
        company_name: companyName.trim(),
        company_slug: slug.trim(),
        full_name: fullName.trim(),
        email: email.trim(),
        password,
      });
      router.replace("/dashboard");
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

        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="company-name">Company name</Label>
            <Input
              id="company-name"
              value={companyName}
              onChange={(event) => handleCompanyName(event.target.value)}
              placeholder="Acme Inc."
              autoComplete="organization"
              disabled={pending}
              aria-invalid={Boolean(errors.companyName)}
              aria-describedby={
                errors.companyName ? "company-name-error" : undefined
              }
              required
            />
            {errors.companyName && (
              <p id="company-name-error" className="text-xs text-destructive">
                {errors.companyName}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="slug">Workspace slug</Label>
            <Input
              id="slug"
              value={slug}
              onChange={(event) => handleSlug(event.target.value)}
              placeholder="acme"
              autoComplete="off"
              autoCapitalize="none"
              spellCheck={false}
              disabled={pending}
              aria-invalid={Boolean(errors.slug)}
              aria-describedby={errors.slug ? "slug-error" : "slug-hint"}
              required
            />
            {errors.slug ? (
              <p id="slug-error" className="text-xs text-destructive">
                {errors.slug}
              </p>
            ) : (
              <p id="slug-hint" className="text-xs text-muted-foreground">
                Used at sign in. Cannot be changed.
              </p>
            )}
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="full-name">Full name</Label>
          <Input
            id="full-name"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            placeholder="Ada Lovelace"
            autoComplete="name"
            disabled={pending}
            aria-invalid={Boolean(errors.fullName)}
            aria-describedby={errors.fullName ? "full-name-error" : undefined}
            required
          />
          {errors.fullName && (
            <p id="full-name-error" className="text-xs text-destructive">
              {errors.fullName}
            </p>
          )}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="signup-email">Work email</Label>
          <Input
            id="signup-email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@company.com"
            autoComplete="email"
            disabled={pending}
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? "signup-email-error" : undefined}
            required
          />
          {errors.email && (
            <p id="signup-email-error" className="text-xs text-destructive">
              {errors.email}
            </p>
          )}
        </div>

        <PasswordField
          id="signup-password"
          label="Password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          error={errors.password}
          hint="At least 8 characters."
          disabled={pending}
        />

        <PasswordField
          id="confirm-password"
          label="Confirm password"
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
          {pending ? "Creating workspace…" : "Create workspace"}
        </Button>
      </form>

      <p className="mt-6 text-center text-[13px] text-muted-foreground">
        Already have an account?{" "}
        <Link
          href="/login"
          className="font-medium text-foreground underline underline-offset-4 decoration-border hover:decoration-foreground"
        >
          Sign in
        </Link>
      </p>
    </motion.div>
  );
}
