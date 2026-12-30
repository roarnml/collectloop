"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, Card, ErrorAlert, Field, inputClass } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";

const MIN_PASSWORD = 8;
const TOO_SHORT = `Use at least ${MIN_PASSWORD} characters.`;

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (submitting) return;
    const v: Record<string, string> = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) v.email = "Enter a valid email address.";
    if (!fullName.trim()) v.full_name = "Enter your name.";
    if (password.length < MIN_PASSWORD) v.password = TOO_SHORT;
    if (confirm !== password) v.confirm = "Passwords don't match.";
    if (!acceptedTerms) v.terms = "You must agree to the Terms & Conditions to create an account.";
    setErrors(v);
    setFormError(null);
    if (Object.keys(v).length) return;

    setSubmitting(true);
    try {
      await api.register({ full_name: fullName.trim(), email: email.trim(), password });
      // Next.js keeps this page alive in the background and restores its state
      // on a later visit, so reset it instead of leaving it mid-submit.
      setPassword("");
      setConfirm("");
      setSubmitting(false);
      router.replace("/setup");
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fieldErrors);
      setFormError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <Card className="p-6">
      <h1 className="text-xl font-semibold text-ink">Create your account</h1>
      <p className="mt-1 text-sm text-muted">Then add your business and start sending payment requests.</p>

      <form onSubmit={onSubmit} noValidate className="mt-6 flex flex-col gap-4">
        {formError && (
          <ErrorAlert>{formError}</ErrorAlert>
        )}
        <Field label="Your name" htmlFor="full_name" error={errors.full_name}>
          <input
            id="full_name"
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            aria-invalid={!!errors.full_name}
            maxLength={150}
            className={inputClass}
          />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email}>
          <input
            id="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={!!errors.email}
            className={inputClass}
          />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password} hint={`At least ${MIN_PASSWORD} characters.`}>
          <input
            id="password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={!!errors.password}
            className={inputClass}
          />
        </Field>
        <Field label="Confirm password" htmlFor="confirm" error={errors.confirm}>
          <input
            id="confirm"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            aria-invalid={!!errors.confirm}
            className={inputClass}
          />
        </Field>
        <div className="flex flex-col gap-1">
          <label className="flex items-start gap-2.5 text-sm text-ink">
            <input
              type="checkbox"
              checked={acceptedTerms}
              onChange={(e) => setAcceptedTerms(e.target.checked)}
              className="mt-1 size-4 rounded border-line text-brand"
            />
            <span>
              I agree to the{" "}
              <Link href="/terms" target="_blank" className="font-medium text-brand underline">
                PayTrain Terms &amp; Conditions
              </Link>
              .
            </span>
          </label>
          {errors.terms && <p className="text-xs text-bad">{errors.terms}</p>}
        </div>
        <Button type="submit" loading={submitting} className="mt-2 w-full">
          Create account
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-brand hover:underline">
          Sign in
        </Link>
      </p>
    </Card>
  );
}
